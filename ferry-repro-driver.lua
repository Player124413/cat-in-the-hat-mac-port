-- Ferry repro driver (Claude). Runs against a portable sandbox copy only.
return function(game)
  local V = os.getenv("V") or "as_is"
  local S = require("src.core.SaveData")
  local root = S.portableBaseDir()
  assert(root and root:find("scratchpad/sandbox", 1, true), "refusing to run outside sandbox: " .. tostring(root))
  print("ROOT", root, "VARIANT", V)
  local Runtime = require("src.core.game3.runtime")
  local Field = require("src.core.game3.field")
  local Player = require("src.core.game3.player")
  local Map = require("src.core.game3.map")
  local Choice = require("src.ui.game3.choice")
  local Message = require("src.ui.game3.message")
  local frame = 0
  local function step(n) for _ = 1, n or 1 do frame = frame + 1; coroutine.yield() end end
  local function tap(key)
    print("TAP", frame + 1, key)
    love.keypressed(key, key, false); step(); love.keyreleased(key)
  end
  local trace = false
  local events = {}
  local function ev(s) events[#events + 1] = s; print(s) end
  local multi, confirm, autoPick, draw, show = Choice.multi, Choice.confirm, Choice.autoPick, Choice.draw, Message.show
  function Message.show(body, ...)
    local r = show(body, ...)
    if trace then ev(("MSG f=%d revealed=%s/%s text=%s"):format(frame, tostring(Message._revealed), tostring(Message._total), tostring(body):gsub("%s+", " "):sub(1, 60))) end
    return r
  end
  local openFrame
  function Choice.multi(labels, def, ...)
    openFrame = frame
    if trace then ev(("OPEN f=%d labels=%s A_down_this_frame=%s"):format(frame, table.concat(labels, "/"), tostring(game.input:wasPressed("a")))) end
    return multi(labels, def, ...)
  end
  function Choice.confirm(...)
    if trace then ev(("CONFIRM f=%d cursor=%d (%s) sameFrameAsOpen=%s"):format(frame, Choice.cursor, tostring(Choice.options and Choice.options[Choice.cursor]), tostring(frame == openFrame))) end
    return confirm(...)
  end
  function Choice.autoPick(...) if trace then ev("AUTOPICK " .. tostring(...)) end return autoPick(...) end
  local drawn = 0
  function Choice.draw(...) if trace and Choice.active then drawn = drawn + 1 end return draw(...) end

  local ELEV = V:match("^elev") ~= nil
  if ELEV then S.setActiveSlot("firered", "slot1") end
  game:_handleBootAction({ action = "continue" })
  for i = 1, 3000 do
    if game.phase == "quest_log" and i % 25 == 0 then tap("z") end
    if game.phase == "field" then break end
    step()
  end
  assert(game.phase == "field", "phase " .. tostring(game.phase))
  step(100)
  local sess = game.session
  local function snapshot()
    local p = {}
    for i, m in ipairs(sess.party or {}) do p[i] = tostring(m.species) .. ":" .. tostring(m.level) end
    return ("name=%s money=%s party=%s"):format(tostring(sess.name), tostring(sess.money), table.concat(p, ","))
  end
  local before = snapshot()
  print("LOADED", Map.current, Player.cellX, Player.cellY, "opts:", game.options.uiLayout, game.options.tilt,
    require("src.core.game3.options").block(game.options).buttonMode, before)
  if ELEV then
    if Field.isLocked() then Map.load(Runtime._mod, game, Map.current, { x = 0, y = 3, facing = "up" }) end
  else
    Map.load(Runtime._mod, game, "FR_TWO_ISLAND_HARBOR", { x = 8, y = 5, facing = "down" })
  end
  step(90)
  print("AT", Map.current, Player.cellX, Player.cellY, Player.facing, "locked=", Field.isLocked())

  trace = true
  tap("z") -- one A press at the sailor
  for _ = 1, 400 do if Choice.active then break end; step() end
  step(20)
  local openAfter = Choice.active
  print(("RESULT_AFTER_ONE_A menuOpen=%s drawCalls=%d options=%s message=%s"):format(
    tostring(openAfter), drawn, Choice.options and table.concat(Choice.options, "/") or "-",
    tostring(Message.isOpen())))
  if ELEV then print("VERDICT", V, openAfter and "MENU_SHOWN" or "MENU_SKIPPED", Map.current); love.event.quit(0); return end
  if openAfter then
    tap("down"); step(5)
    print("CURSOR", Choice.cursor, Choice.options[Choice.cursor])
    game.capturePath = root .. "/" .. V .. "-menu.png"; step(4)
    tap("z")
  end
  for _ = 1, 60 do
    if Map.current ~= "FR_TWO_ISLAND_HARBOR" then break end
    if Message.isOpen() and Message.isWaiting() and not Choice.active then tap("z") end
    step(15)
  end
  step(120)
  print("ARRIVAL", Map.current, Player.cellX, Player.cellY)
  game.capturePath = root .. "/" .. V .. "-arrival.png"; step(4)
  if Map.current == "FR_THREE_ISLAND_HARBOR" then
    assert(game:saveGame(), "save failed")
    local saved = assert(S.load("firered"))
    print("SAVED_RELOADED map=", saved.map, "before:", before, "after:", snapshot())
  end
  print("VERDICT", V, openAfter and "MENU_SHOWN" or "MENU_SKIPPED", Map.current)
  love.event.quit(0)
end
