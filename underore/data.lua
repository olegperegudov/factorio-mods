-- data.lua — data stage. Регистрируем item↔entity для входа в пещеру и
-- отдельный entity-маркер выхода (создаётся программно при генерации
-- пещеры из control.lua).
--
-- Архитектура: ОБЕ метки — entity (single 192×192 sprite), не tile.
-- Tile-quad 3×3 одинаковых тайлов даёт визуальную "сетку" из повторяющихся
-- картинок — некрасиво. Один большой entity-sprite на полу даёт цельный
-- образ без швов.

local ICON         = "__underore__/graphics/icons/cave-entrance.png"     -- 64×64, hotbar/inventory
local ENTRANCE_192 = "__underore__/graphics/icons/cave-entrance-192.png" -- 192×192 HD, на земле + halo
local EXIT_192     = "__underore__/graphics/icons/cave-exit-192.png"     -- 192×192 HD, на земле + halo

-- Базовый shared набор полей для entity-маркеров teleport-pad'ов.
-- Обе entity (вход и выход) — 3×3 в игровых тайлах, без коллизии,
-- неминируемые в нашей логике (вход — выкапывается item'ом, выход —
-- создаётся скриптом и игрок не должен его трогать вручную).
local function make_pad(name, sprite_192, minable_result)
    return {
        type     = "simple-entity-with-owner",
        name     = name,
        icon     = ICON,                        -- хоть и не для инвентаря у выхода — engine требует
        icon_size = 64,
        flags    = { "placeable-neutral", "player-creation" },
        collision_box  = { { -0.05, -0.05 }, { 0.05, 0.05 } },
        collision_mask = { layers = {} },        -- игрок проходит сквозь, чтобы попадать на тайл entity
        selection_box  = { { -1.5, -1.5 }, { 1.5, 1.5 } },  -- 3×3 в game-tiles
        picture = {
            filename = sprite_192,
            width    = 320,
            height   = 320,
            scale    = 0.5,                      -- HD: 320 sprite-px / 64 tile-px-HD = 5 game-tiles render
                                                 -- (collision/selection остаются 3×3, sprite шире на 1 tile с каждой
                                                 -- стороны — хватает чтобы halo не упирался в границы canvas)
        },
        max_health = 100,
        minable    = minable_result and { mining_time = 0.5, result = minable_result } or nil,
    }
end

data:extend({
    {
        type         = "item",
        name         = "cave-entrance",
        icon         = ICON,
        icon_size    = 64,
        stack_size   = 50,
        place_result = "cave-entrance",
        subgroup     = "other",
        order        = "z[cave-entrance]",
    },
    make_pad("cave-entrance", ENTRANCE_192, "cave-entrance"),
    -- cave-exit без minable — игрок не должен выкопать выход и положить
    -- куда-нибудь ещё. Entity создаётся скриптом, лежит до удаления пещеры.
    make_pad("cave-exit", EXIT_192, nil),
})
