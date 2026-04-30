-- control.lua — runtime для underore v0.2.x (cliff-style entrance).
--
-- Сценарии:
--   A. on_built_entity → 'cave-entrance' поставлен → создаём pocket-surface,
--      кладём пол 32×32, регистрируем entrance↔cave binding, спавним
--      'cave-exit' внутри пещеры в северной части.
--   B. on_player_changed_position →
--      - На обычной surface: ищем 'cave-entrance' к северу от игрока,
--        проверяем что игрок в doorway-band'е (3-tile-wide, 1 tile южнее
--        южной кромки cliff'а). Match → teleport в пещеру.
--      - Внутри пещеры: то же, но ищем 'cave-exit' и telepoint'им наружу.
--
-- Storage:
--   storage.caves[entry_unit_number] = { cave_surface, return_position, return_surface }
--   storage.exits[cave_surface_idx]  = { return_position, return_surface }
--   storage.next_id — монотонный счётчик для уникальных имён surface'ов.

local CAVE_PREFIX  = "underore-cave-"
local FLOOR_HALF   = 16                          -- floor 32×32 от (-16,-16) до (15,15)
local FLOOR_TILE   = "dirt-3"                    -- vanilla коричневая земля
local WALL_TILE    = "out-of-map"                -- невидимая граница пещеры

-- Cliff entity — 13×5, центр в position, южная кромка = position.y + 2.5.
local COLL_HALF_W  = 6.5
local COLL_HALF_H  = 2.5

-- Doorway: 3-tile-wide band, центрирован под cliff'ом, начинается сразу
-- ЮЖНЕЕ южной кромки. Игрок попадает в band при подходе с юга — telepoint.
-- DOORWAY_HALF_W = 1.5 → ширина 3 tile.
-- DOORWAY_DEPTH = 1.0 → глубина band'а на 1 tile к югу от cliff edge.
local DOORWAY_HALF_W = 1.5
local DOORWAY_DEPTH  = 1.0

-- Расположение exit'а внутри пещеры: cliff в северной части, doorway смотрит
-- на юг (как и положено). Игрок спавнится южнее cliff'а и сбоку от doorway,
-- идёт на север, упирается в doorway exit-cliff'а — telepoint наружу.
local CAVE_EXIT_POS  = { 0, -8 }                 -- центр exit cliff entity

-- Спавн-смещение от центра cliff'а (используется и для входа в пещеру, и для
-- возврата наружу). Близко (1 tile южнее doorway-band'а), но со сдвигом на
-- запад: если игрок бежал на север в момент телепорта, после спавна он
-- продолжит бежать → упрётся в левый край самой скалы (cliff body, x ∈
-- [-6.5, -1.5] — твёрдая стена), а не зацепит doorway-band x ∈ [-1.5, +1.5].
-- |X| = 3 > DOORWAY_HALF_W = 1.5 → анти-луп гарантирован геометрически.
local SPAWN_OFFSET_X = -3.0
local SPAWN_OFFSET_Y = COLL_HALF_H + DOORWAY_DEPTH + 1.0  -- = 4.5

local CAVE_SPAWN_POS = { CAVE_EXIT_POS[1] + SPAWN_OFFSET_X,
                         CAVE_EXIT_POS[2] + SPAWN_OFFSET_Y }


local function init_storage()
    storage.caves   = storage.caves or {}
    storage.exits   = storage.exits or {}
    storage.next_id = storage.next_id or 0
end

script.on_init(init_storage)
script.on_configuration_changed(init_storage)


local function build_cave_surface()
    storage.next_id = storage.next_id + 1
    local id = storage.next_id

    -- Map gen на новом surface. Принудительно прогоняем chunk gen ДО
    -- set_tiles, иначе биом догонит и перетрёт пол.
    local surface = game.create_surface(CAVE_PREFIX .. id, {
        width  = (FLOOR_HALF + 1) * 2,
        height = (FLOOR_HALF + 1) * 2,
    })
    surface.daytime = 0
    surface.freeze_daytime = true
    surface.request_to_generate_chunks({ 0, 0 }, math.ceil(FLOOR_HALF / 32) + 1)
    surface.force_generate_chunk_requests()

    -- Floor + кольцо стен по периметру.
    local tiles = {}
    for x = -FLOOR_HALF - 1, FLOOR_HALF do
        for y = -FLOOR_HALF - 1, FLOOR_HALF do
            local is_border = x == -FLOOR_HALF - 1 or x == FLOOR_HALF
                           or y == -FLOOR_HALF - 1 or y == FLOOR_HALF
            tiles[#tiles + 1] = {
                name     = is_border and WALL_TILE or FLOOR_TILE,
                position = { x, y },
            }
        end
    end
    surface.set_tiles(tiles)

    -- Чистим decoratives и entities, которые map gen накидал ДО force_generate.
    local clear_area = {
        { -FLOOR_HALF - 1, -FLOOR_HALF - 1 },
        {  FLOOR_HALF + 1,  FLOOR_HALF + 1 },
    }
    surface.destroy_decoratives{ area = clear_area }
    for _, ent in pairs(surface.find_entities(clear_area)) do
        if ent.valid and ent.name ~= "character" then
            ent.destroy()
        end
    end

    -- Exit-cliff в северной части пещеры. raise_built=false: не триггерит
    -- on_built_entity (избегаем рекурсивного создания пещеры внутри пещеры).
    local exit_ent = surface.create_entity{
        name        = "cave-exit",
        position    = CAVE_EXIT_POS,
        force       = "neutral",
        raise_built = false,
    }
    log("[underore] cave=" .. surface.name .. " exit-entity@(" ..
        CAVE_EXIT_POS[1] .. "," .. CAVE_EXIT_POS[2] .. ")=" ..
        (exit_ent and exit_ent.valid and "ok" or "FAILED"))
    return surface
end


-- Ищем cliff'ы (entrance или exit) к северу от игрока, проверяем что
-- игрок в doorway-band'е южнее cliff edge.
--
-- Аргументы:
--   surface — на чём искать.
--   pos     — позиция игрока.
--   name    — имя entity ("cave-entrance" или "cave-exit").
--
-- Возвращает entity если match, иначе nil.
local function find_doorway_cliff(surface, pos, name)
    -- Bounding box поиска: точно над игроком в радиусе DOORWAY_HALF_W по X
    -- и от ~0 до COLL_HALF_H + DOORWAY_DEPTH + small по Y (на сколько cliff
    -- может быть к северу). Cliff center.y = pos.y - DOORWAY_DEPTH - COLL_HALF_H,
    -- т.е. ~3.5 севернее игрока. Пробежим ±1 tile запас.
    local search_area = {
        { pos.x - DOORWAY_HALF_W - 0.5, pos.y - COLL_HALF_H - DOORWAY_DEPTH - COLL_HALF_H - 0.5 },
        { pos.x + DOORWAY_HALF_W + 0.5, pos.y - COLL_HALF_H + 0.5 },
    }
    local hits = surface.find_entities_filtered{ name = name, area = search_area }
    for _, ent in pairs(hits) do
        local dx = pos.x - ent.position.x
        local dy = pos.y - ent.position.y
        local in_doorway_x = math.abs(dx) <= DOORWAY_HALF_W
        local in_doorway_y = dy >= COLL_HALF_H and dy <= COLL_HALF_H + DOORWAY_DEPTH
        if in_doorway_x and in_doorway_y then
            return ent
        end
    end
    return nil
end


script.on_event(defines.events.on_built_entity, function(event)
    local entity = event.entity
    if not (entity and entity.valid and entity.name == "cave-entrance") then
        return
    end
    -- Force = neutral: bitters игнорируют как природный объект, не атакуют
    -- как player-building. (player-mineable остаётся.)
    entity.force = "neutral"

    local cave = build_cave_surface()
    -- return_position: игрок при выходе появляется южнее cliff'а и западнее
    -- doorway centerline. См. SPAWN_OFFSET_* выше — анти-луп через сдвиг по X.
    local return_pos = {
        x = entity.position.x + SPAWN_OFFSET_X,
        y = entity.position.y + SPAWN_OFFSET_Y,
    }
    storage.caves[entity.unit_number] = {
        cave_surface    = cave.index,
        return_position = return_pos,
        return_surface  = entity.surface.index,
    }
    storage.exits[cave.index] = {
        return_position = return_pos,
        return_surface  = entity.surface.index,
    }
end)


script.on_event(defines.events.on_player_changed_position, function(event)
    local player = game.get_player(event.player_index)
    if not (player and player.valid) then return end

    local surface = player.surface
    local pos     = player.position

    -- Внутри пещеры? — ищем exit-cliff.
    local exit_link = storage.exits[surface.index]
    if exit_link then
        local exit_ent = find_doorway_cliff(surface, pos, "cave-exit")
        if exit_ent then
            local back = game.surfaces[exit_link.return_surface]
            if back and back.valid then
                player.teleport(exit_link.return_position, back)
                player.print("[underore] left cave")
            end
        end
        return
    end

    -- Снаружи: ищем entrance-cliff и его cave.
    local entry = find_doorway_cliff(surface, pos, "cave-entrance")
    if entry and entry.unit_number then
        local link = storage.caves[entry.unit_number]
        if link then
            local cave = game.surfaces[link.cave_surface]
            if cave and cave.valid then
                player.teleport(CAVE_SPAWN_POS, cave)
                player.print("[underore] entered cave " .. cave.name)
            end
        end
    end
end)
