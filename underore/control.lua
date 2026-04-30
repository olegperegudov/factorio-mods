-- control.lua — runtime-логика мода underore.
--
-- Сценарии:
--   A. on_built_entity → cave-entrance поставлен → создаём pocket-surface,
--      кладём пол, регистрируем связку, спавним entity 'cave-exit'
--      внутри пещеры как single-sprite-маркер выхода.
--   B. on_player_changed_position →
--      - Внутри пещеры: ищем entity 'cave-exit' рядом → telepoint обратно.
--      - На обычной surface: ищем entity 'cave-entrance' → telepoint в пещеру.
--
-- Storage:
--   storage.caves[entry_unit_number] = {cave_surface_idx, return_pos, return_surface_idx}
--   storage.exits[cave_surface_idx]  = {return_pos, return_surface_idx}
--   storage.next_id — монотонный счётчик для уникальных имён surface'ов.

local CAVE_PREFIX = "underore-cave-"
local FLOOR_HALF  = 8                       -- floor 16×16 от (-8,-8) до (7,7)
local FLOOR_TILE  = "dirt-3"                -- vanilla коричневая земля; не concrete (грязь, не цемент)
local WALL_TILE   = "out-of-map"            -- невидимая граница пещеры

-- Позиция entity-выхода внутри пещеры. Спавн игрока в (0, 0), exit в (3, 0)
-- — три тайла к востоку. Достаточно далеко чтобы не словить мгновенный
-- exit-trigger при появлении на surface.
local EXIT_POS = { 3, 0 }

-- Радиус для find_entities_filtered. 3×3 entity (полу-размер 1.5) +
-- player half ~0.4 + запас.
local DETECT_RADIUS = 2.0

-- Куда возвращать игрока при выходе — N тайлов к югу от центра entity-входа,
-- чтобы оказаться ВНЕ DETECT_RADIUS и не словить мгновенный re-trigger
-- (loop "вышел → попал на entity → опять вошёл").
local RETURN_OFFSET_Y = 2.5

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

    -- Map gen на новом surface: chunks помечаются для генерации
    -- асинхронно. Принудительно прогоняем chunk gen до конца ДО set_tiles
    -- (иначе биом догонит и перетрёт наши тайлы).
    local surface = game.create_surface(CAVE_PREFIX .. id, {
        width  = (FLOOR_HALF + 1) * 2,
        height = (FLOOR_HALF + 1) * 2,
    })
    surface.daytime = 0
    surface.freeze_daytime = true
    surface.request_to_generate_chunks({ 0, 0 }, 2)
    surface.force_generate_chunk_requests()

    -- Простая разметка: floor внутри bbox, кольцо стен по периметру.
    -- Без exit-tiles — выход теперь entity-маркер, спавним ниже.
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
    -- Тайлы set_tiles перебил, но decoratives и entities — отдельный слой.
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

    -- Выход — единый sprite 3×3 на полу. raise_built=false: не триггерит
    -- on_built_entity, чтобы не зациклить обработчик.
    local exit_ent = surface.create_entity{
        name     = "cave-exit",
        position = EXIT_POS,
        force    = "neutral",
        raise_built = false,
    }
    log("[underore] cave=" .. surface.name .. " exit-entity@(" ..
        EXIT_POS[1] .. "," .. EXIT_POS[2] .. ")=" ..
        (exit_ent and exit_ent.valid and "ok" or "FAILED"))
    return surface
end

script.on_event(defines.events.on_built_entity, function(event)
    local entity = event.entity
    if not (entity and entity.valid and entity.name == "cave-entrance") then
        return
    end
    -- Меняем force на neutral сразу: иначе entity принадлежит player и
    -- биттеры её атакуют как обычное здание игрока. Neutral structures
    -- они игнорируют. Destructible остаётся (можно взорвать вручную).
    entity.force = "neutral"
    local cave = build_cave_surface()
    local return_pos = {
        x = entity.position.x,
        y = entity.position.y + RETURN_OFFSET_Y,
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

    -- Внутри пещеры: ищем entity 'cave-exit' рядом.
    local exit_link = storage.exits[surface.index]
    if exit_link then
        local hits = surface.find_entities_filtered{
            name     = "cave-exit",
            position = pos,
            radius   = DETECT_RADIUS,
        }
        if hits[1] then
            local back = game.surfaces[exit_link.return_surface]
            if back and back.valid then
                player.teleport(exit_link.return_position, back)
                player.print("[underore] left cave")
            end
        end
        return
    end

    -- На обычной surface: ищем entity 'cave-entrance'.
    local hits = surface.find_entities_filtered{
        name     = "cave-entrance",
        position = pos,
        radius   = DETECT_RADIUS,
    }
    local entry = hits[1]
    if entry and entry.unit_number then
        local link = storage.caves[entry.unit_number]
        if link then
            local cave = game.surfaces[link.cave_surface]
            if cave and cave.valid then
                player.teleport({ 0, 0 }, cave)
                player.print("[underore] entered cave " .. cave.name)
            end
        end
    end
end)
