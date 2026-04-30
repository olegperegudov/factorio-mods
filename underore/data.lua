-- data.lua — data stage. Cliff-стиль entity для входа/выхода в пещеру.
--
-- v0.2.x редизайн: было — flat 3×3 sprite на полу, no collision, walk-on-top
-- триггерил teleport. Стало — solid 3D-mound 13×5 с южным doorway: cliff
-- блокирует прохождение, teleport триггерится при подходе к doorway-band'у
-- с юга (script-side, см. control.lua).

-- Inventory icon (64×64) — отдельный от world-sprite'а, генерится
-- build_cliff_assets.py как square-crop'нутая версия очищенного исходника.
local ICON_64       = "__underore__/graphics/icons/cave-entrance.png"
local ENTRANCE_FULL = "__underore__/graphics/icons/cave-entrance-cliff.png"
local EXIT_FULL     = "__underore__/graphics/icons/cave-exit-cliff.png"

-- Размеры sprite'а (HD, 64 px / game tile). 13 wide × 6 tall — заданы
-- build_cliff_assets.py'ем после bbox-crop'а исходника. См. printout
-- скрипта или PR commit message.
local SPRITE_W_PX = 832    -- 13 game-tiles
local SPRITE_H_PX = 384    -- 6  game-tiles

-- Collision footprint: 13×5 в game tiles, по центру entity.position.
-- Doorway "пробит" не в collision'е (collision цельный), а в логике:
-- player подходит с юга, попадает в band ниже cliff'а — script telepoint'ит
-- его до того, как он упрётся в южную грань.
local COLL_HALF_W = 6.5    -- 13 / 2
local COLL_HALF_H = 2.5    -- 5  / 2

-- shift.y для picture: совмещаем низ sprite'а с южной кромкой collision'а.
-- Sprite center.y = entity.y + shift.y. Sprite высота = SPRITE_H_PX / 64 = 6
-- tiles. Низ sprite'а = sprite center.y + 3. Хотим = COLL_HALF_H = +2.5,
-- => shift.y = +2.5 - 3 = -0.5. Sprite торчит 1 tile севернее северной
-- кромки collision'а — небольшой over-draw для визуальной "высоты" mound'а.
local SPRITE_SHIFT_Y = -0.5

local function make_cliff(name, sprite_full, minable_result)
    return {
        type      = "simple-entity-with-owner",
        name      = name,
        icon      = ICON_64,
        icon_size = 64,
        flags     = {
            "placeable-neutral",
            "player-creation",
            "not-rotatable",
        },
        -- collision_box / selection_box идентичны: 13×5 footprint.
        -- collision_mask убран → дефолтная маска simple-entity-with-owner
        -- = блокирует игрока, юнитов, здания и спрайты построек (по сути
        -- "vanilla-cliff style" блокировка).
        collision_box  = { { -COLL_HALF_W, -COLL_HALF_H }, { COLL_HALF_W, COLL_HALF_H } },
        selection_box  = { { -COLL_HALF_W, -COLL_HALF_H }, { COLL_HALF_W, COLL_HALF_H } },
        picture = {
            filename = sprite_full,
            width    = SPRITE_W_PX,
            height   = SPRITE_H_PX,
            shift    = { 0, SPRITE_SHIFT_Y },
            scale    = 0.5,                      -- HD asset → game scale
        },
        max_health = 200,
        minable    = minable_result and { mining_time = 1.0, result = minable_result } or nil,
    }
end

data:extend({
    {
        type         = "item",
        name         = "cave-entrance",
        icon         = ICON_64,
        icon_size    = 64,
        stack_size   = 50,
        place_result = "cave-entrance",
        subgroup     = "other",
        order        = "z[cave-entrance]",
    },
    make_cliff("cave-entrance", ENTRANCE_FULL, "cave-entrance"),
    -- cave-exit: minable=nil → игрок не может выкопать выход. Создаётся
    -- скриптом в build_cave_surface(), живёт пока пещера существует.
    make_cliff("cave-exit",     EXIT_FULL,     nil),
})
