class_name MmGameSession
extends RefCounted

signal cavern_loaded(cavern_index: int, cavern_name: String)
signal item_collected(item_index: int, score: int)
signal portal_opened()
signal willy_jumped(jump_tick: int)
signal willy_died(reason: String, lives_remaining: int)
signal cavern_cleared(cavern_index: int, bonus_score: int)
signal game_over(final_score: int)
signal victory(final_score: int)
signal tile_crumbled(col: int, row: int, stage: int)
signal extra_life(lives_remaining: int)

var cavern_db: MmCavernData
var rules: MmConstants.GameplayRules
var willy: MmWillySim = MmWillySim.new()

var current_cavern_index: int = 0
var current_cavern: Dictionary = {}
var grid: Array = [] # 16x32 Strings
var crumble_stages: Dictionary = {} # Vector2i -> int (0..8)
var items: Array[Dictionary] = [] # {x, y, collected}
var portal_pos: Vector2i = Vector2i.ZERO
var portal_open: bool = false
var conveyor: Dictionary = {}
var guardians: Array[MmGuardianSim] = []
var solar_beam_cells: Array[Vector2i] = []

var kong_switches: Array[Dictionary] = [] # {x, y, flipped}
var kong_flipped: bool = false

var score: int = 0
var high_score: int = 0
var lives: int = 5
var air_remaining: float = 27.0
var air_max: float = 27.0
var tick_count: int = 0
var is_game_over: bool = false
var is_victory: bool = false
var _next_extra_life_score: int = MmConstants.EXTRA_LIFE_SCORE
var _death_cooldown: int = 0

func _init(db: MmCavernData = null, p_rules: MmConstants.GameplayRules = null) -> void:
	cavern_db = db if db != null else MmCavernData.new()
	rules = p_rules if p_rules != null else MmConstants.GameplayRules.reimagined_preset()

func start_new_game(start_cavern: int = 0) -> void:
	score = 0
	lives = rules.starting_lives
	_next_extra_life_score = MmConstants.EXTRA_LIFE_SCORE
	is_game_over = false
	is_victory = false
	_death_cooldown = 0
	load_cavern(start_cavern)

func load_cavern(index: int) -> void:
	current_cavern_index = clampi(index, 0, maxi(0, cavern_db.get_cavern_count() - 1))
	current_cavern = cavern_db.get_cavern(current_cavern_index)
	if current_cavern.is_empty():
		return

	grid.clear()
	for row_arr in current_cavern.get("grid", []):
		grid.append(row_arr.duplicate())

	crumble_stages.clear()
	items.clear()
	for it in current_cavern.get("items", []):
		items.append({
			"x": int(it.get("x", 0)),
			"y": int(it.get("y", 0)),
			"collected": false,
		})

	var p_dict: Dictionary = current_cavern.get("portal", {})
	portal_pos = Vector2i(int(p_dict.get("x", 0)), int(p_dict.get("y", 0)))
	portal_open = items.is_empty()

	conveyor = current_cavern.get("conveyor", {}).duplicate()
	willy.reset_from_cavern(current_cavern)

	air_max = float(current_cavern.get("air_cells", 27))
	air_remaining = air_max
	tick_count = 0
	_death_cooldown = 0

	guardians.clear()
	var special: String = str(current_cavern.get("special", "none"))
	for hg in current_cavern.get("horizontal_guardians", []):
		guardians.append(MmGuardianSim.from_horizontal(hg))
	for vg in current_cavern.get("vertical_guardians", []):
		guardians.append(MmGuardianSim.from_vertical(vg, special == "skylab"))
	if special == "eugene":
		guardians.append(MmGuardianSim.create_eugene())
	elif special == "kong":
		guardians.append(MmGuardianSim.create_kong())
		kong_switches = [
			{"x": 6, "y": 0, "flipped": false},
			{"x": 18, "y": 0, "flipped": false},
		]
		kong_flipped = false
	else:
		kong_switches.clear()
		kong_flipped = false

	solar_beam_cells.clear()
	cavern_loaded.emit(current_cavern_index, str(current_cavern.get("name", "")))

func quick_restart_cavern() -> void:
	if not is_game_over and not is_victory:
		load_cavern(current_cavern_index)

func warp_to_cavern(index: int) -> void:
	if cavern_db.get_cavern_count() == 0:
		return
	is_game_over = false
	is_victory = false
	if lives <= 0 and not rules.infinite_lives:
		lives = rules.starting_lives
	load_cavern(clampi(index, 0, cavern_db.get_cavern_count() - 1))

func step_tick(input: Dictionary) -> void:
	if is_game_over or is_victory or current_cavern.is_empty():
		return
	if _death_cooldown > 0:
		_death_cooldown -= 1
		if _death_cooldown == 0:
			load_cavern(current_cavern_index)
		return

	tick_count += 1
	willy.prev_x_px = willy.x_px
	willy.prev_y_px = willy.y_px

	_step_willy_vertical(input)
	if not willy.alive:
		return
	_step_willy_horizontal(input)
	_step_guardians()
	_step_solar_beam()
	_check_items_and_switches()
	_check_hazards()
	if not willy.alive:
		return
	_check_portal()
	_step_air()

func _tile_at(col: int, row: int) -> String:
	if col < 0 or col >= MmConstants.GRID_COLS:
		return "wall"
	if row < 0:
		return "empty"
	if row >= MmConstants.GRID_ROWS:
		return "floor"
	return str(grid[row][col])

func _is_solid(tile: String) -> bool:
	return tile == "floor" or tile == "crumbling" or tile == "wall" or tile == "conveyor"

func _cells_below_willy() -> Array[Vector2i]:
	var foot_row: int = (willy.y_px + MmConstants.WILLY_H) >> 3
	var left_col: int = (willy.x_px + 3) >> 3
	var right_col: int = (willy.x_px + 12) >> 3
	var out: Array[Vector2i] = [Vector2i(left_col, foot_row)]
	if right_col != left_col:
		out.append(Vector2i(right_col, foot_row))
	return out

func _is_supported() -> bool:
	if (willy.y_px & 7) != 0:
		return false
	for c in _cells_below_willy():
		if _is_solid(_tile_at(c.x, c.y)):
			return true
	return false

func _crumble_under_feet() -> void:
	if (willy.y_px & 7) != 0:
		return
	for c in _cells_below_willy():
		if _tile_at(c.x, c.y) == "crumbling":
			var stage: int = int(crumble_stages.get(c, 0)) + 1
			crumble_stages[c] = stage
			tile_crumbled.emit(c.x, c.y, stage)
			if stage >= MmConstants.CRUMBLE_MAX_STAGE:
				grid[c.y][c.x] = "empty"

func _step_willy_vertical(input: Dictionary) -> void:
	if willy.airborne == 1:
		var delta: int = MmConstants.JUMP_DELTAS[willy.jump_tick]
		willy.y_px = maxi(0, willy.y_px + delta)

		# Ceiling wall check when ascending
		if delta < 0:
			var top_row: int = willy.y_px >> 3
			var lc: int = (willy.x_px + 3) >> 3
			var rc: int = (willy.x_px + 12) >> 3
			if _tile_at(lc, top_row) == "wall" or _tile_at(rc, top_row) == "wall":
				willy.y_px = (top_row + 1) * MmConstants.CELL_PX
				willy.airborne = 2
				willy.fall_ticks = 0
				return

		willy.jump_tick += 1
		willy_jumped.emit(willy.jump_tick)

		# Ground check on descent (steps 13, 16, or end of arc)
		if delta > 0 and _is_supported():
			willy.airborne = 0
			willy.jump_tick = 0
			willy.fall_ticks = 0
			_crumble_under_feet()
			return

		if willy.jump_tick >= MmConstants.JUMP_DELTAS.size():
			willy.airborne = 2
			willy.fall_ticks = 6
	elif willy.airborne >= 2:
		if _is_supported():
			if willy.fall_ticks >= rules.fatal_fall_ticks:
				_kill_willy("fall")
				return
			willy.airborne = 0
			willy.fall_ticks = 0
			_crumble_under_feet()
		else:
			willy.y_px += MmConstants.FALL_PX_PER_TICK
			willy.fall_ticks += 1
			if willy.y_px >= MmConstants.PLAYFIELD_H:
				_kill_willy("pit")
	else:
		# Grounded
		if not _is_supported():
			willy.airborne = 2
			willy.fall_ticks = 1
		else:
			_crumble_under_feet()
			if bool(input.get("jump", false)):
				willy.airborne = 1
				willy.jump_tick = 0
				willy.fall_ticks = 0

func _step_willy_horizontal(input: Dictionary) -> void:
	if willy.airborne >= 2 and not rules.midair_fall_steering:
		return

	var move_dir: int = 0
	var want_left: bool = bool(input.get("left", false))
	var want_right: bool = bool(input.get("right", false))
	if want_left and not want_right:
		move_dir = -1
	elif want_right and not want_left:
		move_dir = 1

	# Conveyor push when grounded on conveyor
	var on_conveyor: bool = false
	var conv_dir: int = -1 if int(conveyor.get("dir", 0)) == 0 else 1
	if willy.airborne == 0:
		for c in _cells_below_willy():
			if _tile_at(c.x, c.y) == "conveyor":
				on_conveyor = true
				break

	if on_conveyor:
		if not rules.allow_conveyor_counter or move_dir == 0:
			move_dir = conv_dir

	if move_dir == 0:
		willy.is_moving = false
		return

	willy.facing = move_dir
	willy.is_moving = true
	var next_x: int = clampi(willy.x_px + move_dir * MmConstants.MOVE_PX_PER_TICK, 0, MmConstants.PLAYFIELD_W - 16)

	# Check wall collision on leading edge
	var check_col: int = (next_x + 3) >> 3 if move_dir < 0 else (next_x + 12) >> 3
	var top_row: int = willy.y_px >> 3
	var bot_row: int = (willy.y_px + MmConstants.WILLY_H - 1) >> 3
	var blocked: bool = false
	for r in range(top_row, bot_row + 1):
		if _tile_at(check_col, r) == "wall":
			blocked = true
			break

	if not blocked:
		willy.x_px = next_x
		willy.anim_frame = (willy.x_px >> 1) & 3

func _step_guardians() -> void:
	for g in guardians:
		if g.alive:
			g.step(portal_open, kong_flipped)

func _step_solar_beam() -> void:
	solar_beam_cells.clear()
	if str(current_cavern.get("special", "none")) != "solar_beam":
		return
	var col: int = 23
	var row: int = 0
	var guard_guard: int = 0
	while col >= 0 and row < MmConstants.GRID_ROWS and guard_guard < 48:
		guard_guard += 1
		if _is_solid(_tile_at(col, row)):
			break
		solar_beam_cells.append(Vector2i(col, row))
		var hit_g: bool = false
		var cell_rect := Rect2i(col * 8, row * 8, 8, 8)
		for g in guardians:
			if g.alive and g.get_rect(0).intersects(cell_rect):
				hit_g = true
				break
		if hit_g:
			col -= 1
		else:
			row += 1

func _check_items_and_switches() -> void:
	var w_rect := willy.get_rect(0)
	for i in range(items.size()):
		if items[i]["collected"]:
			continue
		var ir := Rect2i(int(items[i]["x"]) * 8, int(items[i]["y"]) * 8, 8, 8)
		if w_rect.intersects(ir):
			items[i]["collected"] = true
			_add_score(MmConstants.ITEM_SCORE)
			item_collected.emit(i, score)
			if _all_items_collected() and not portal_open:
				portal_open = true
				portal_opened.emit()

	for sw in kong_switches:
		if not sw["flipped"]:
			var sr := Rect2i(int(sw["x"]) * 8, int(sw["y"]) * 8, 8, 8)
			if w_rect.intersects(sr):
				sw["flipped"] = true
				if kong_switches[0]["flipped"] and kong_switches[1]["flipped"]:
					kong_flipped = true

func _all_items_collected() -> bool:
	for it in items:
		if not it["collected"]:
			return false
	return true

func _check_hazards() -> void:
	var w_rect := willy.get_rect(rules.hitbox_forgiveness_px)

	# Nasty tiles
	var c0: int = clampi(w_rect.position.x >> 3, 0, MmConstants.GRID_COLS - 1)
	var c1: int = clampi((w_rect.position.x + w_rect.size.x - 1) >> 3, 0, MmConstants.GRID_COLS - 1)
	var r0: int = clampi(w_rect.position.y >> 3, 0, MmConstants.GRID_ROWS - 1)
	var r1: int = clampi((w_rect.position.y + w_rect.size.y - 1) >> 3, 0, MmConstants.GRID_ROWS - 1)
	for r in range(r0, r1 + 1):
		for c in range(c0, c1 + 1):
			var t := _tile_at(c, r)
			if t == "nasty_1" or t == "nasty_2":
				_kill_willy("nasty")
				return

	# Guardians
	for g in guardians:
		if g.alive and w_rect.intersects(g.get_rect(rules.hitbox_forgiveness_px)):
			_kill_willy("guardian")
			return

func _check_portal() -> void:
	if not portal_open:
		return
	var p_rect := Rect2i(portal_pos.x * 8, portal_pos.y * 8, 16, 16)
	if willy.get_rect(0).intersects(p_rect):
		var bonus: int = int(air_remaining) * 100
		_add_score(bonus)
		cavern_cleared.emit(current_cavern_index, bonus)
		if current_cavern_index + 1 >= cavern_db.get_cavern_count():
			is_victory = true
			victory.emit(score)
		else:
			load_cavern(current_cavern_index + 1)

func _step_air() -> void:
	var drain: float = 0.015 * rules.air_drain_multiplier
	# Solar beam accelerates air drain
	var w_rect := willy.get_rect(0)
	for cell in solar_beam_cells:
		if w_rect.intersects(Rect2i(cell.x * 8, cell.y * 8, 8, 8)):
			drain *= 6.0
			break
	air_remaining = maxf(0.0, air_remaining - drain)
	if air_remaining <= 0.0:
		_kill_willy("air")

func _add_score(pts: int) -> void:
	score += pts
	if score > high_score:
		high_score = score
	while score >= _next_extra_life_score:
		_next_extra_life_score += MmConstants.EXTRA_LIFE_SCORE
		lives += 1
		extra_life.emit(lives)

func _kill_willy(reason: String) -> void:
	if not willy.alive:
		return
	willy.alive = false
	if not rules.infinite_lives:
		lives -= 1
	willy_died.emit(reason, lives)
	if lives <= 0 and not rules.infinite_lives:
		if rules.cavern_checkpoints:
			lives = rules.starting_lives
			_death_cooldown = 25
		else:
			is_game_over = true
			game_over.emit(score)
	else:
		_death_cooldown = 25
