extends Node2D

const HD_CELL: float = 48.0
const VISUAL_GROUND_OFFSET_PX: float = 13.0
const BOARD_ORIGIN := Vector2(192.0, 56.0)
const BOARD_SIZE := Vector2(32.0 * HD_CELL, 16.0 * HD_CELL) # 1536 x 768

enum ScreenState { TITLE, PLAYING, PAUSED, GAME_OVER, VICTORY }

var _db: MmCavernData = MmCavernData.new()
var _rules: MmConstants.GameplayRules = MmConstants.GameplayRules.reimagined_preset()
var _session: MmGameSession
var _audio: MmAudioManager

var _screen_state: int = ScreenState.TITLE
var _textures: Dictionary = {}
var _item_shader: ShaderMaterial

# Playfield nodes
var _playfield_root: Node2D
var _tiles_layer: Node2D
var _tile_sprites: Array[Array] = [] # [row][col] -> Sprite2D
var _item_sprites: Array[Sprite2D] = []
var _portal_sprite: Sprite2D
var _guardian_sprites: Array[Sprite2D] = []
var _willy_sprite: Sprite2D
var _willy_light: PointLight2D
var _portal_light: PointLight2D
var _solar_beam_layer: Node2D
var _crt_overlay: ColorRect

# HUD & Overlays
var _ui_layer: CanvasLayer
var _hud_panel: Control
var _lbl_cavern: Label
var _lbl_score: Label
var _lbl_lives: Label
var _air_bar_fill: ColorRect
var _title_overlay: Control
var _piano_keys: Array[ColorRect] = []
var _pause_overlay: Control
var _ending_overlay: Control
var _lbl_ending_title: Label
var _lbl_ending_sub: Label
var _title_warp_opt: OptionButton
var _pause_warp_opt: OptionButton

var _anim_clock: float = 0.0
var _shake_amp: float = 0.0
var _sim_tick_divider: int = 4 # 50 Hz / 4 = 12.5 Hz (matches original ZX Spectrum ~12-13 Hz main loop)
var _sim_sub_tick: int = 0
var _jump_latched: bool = false

func _ready() -> void:
	_db.load_from_file("res://data/caverns.json")
	_session = MmGameSession.new(_db, _rules)
	_connect_session_signals()

	_audio = MmAudioManager.new()
	add_child(_audio)

	_item_shader = ShaderMaterial.new()
	_item_shader.shader = load("res://core/shaders/item_glow.gdshader")

	_build_backdrop_and_playfield()
	_build_ui_layers()
	_load_sprite_textures()

	_session.start_new_game(0)
	_rebuild_cavern_visuals()

	if OS.get_environment("MANICMINER_AUTOSTART") == "1":
		_start_game(0)
	else:
		_enter_title()

func _connect_session_signals() -> void:
	_session.cavern_loaded.connect(_on_cavern_loaded)
	_session.item_collected.connect(_on_item_collected)
	_session.portal_opened.connect(_on_portal_opened)
	_session.willy_jumped.connect(_on_willy_jumped)
	_session.willy_died.connect(_on_willy_died)
	_session.cavern_cleared.connect(_on_cavern_cleared)
	_session.game_over.connect(_on_game_over)
	_session.victory.connect(_on_victory)
	_session.tile_crumbled.connect(_on_tile_crumbled)
	_session.extra_life.connect(_on_extra_life)

func _load_canvas_tex(stem: String) -> CanvasTexture:
	if _textures.has(stem):
		return _textures[stem]
	var ct := CanvasTexture.new()
	var diff_path := "res://assets/sprites/%s.png" % stem
	var norm_path := "res://assets/sprites/%s_n.png" % stem
	if ResourceLoader.exists(diff_path):
		ct.diffuse_texture = load(diff_path)
	if ResourceLoader.exists(norm_path):
		ct.normal_texture = load(norm_path)
	_textures[stem] = ct
	return ct

func _load_sprite_textures() -> void:
	for stem in [
		"willy_idle", "willy_walk_0", "willy_walk_1", "willy_walk_2", "willy_walk_3",
		"willy_jump", "willy_fall", "portal_closed", "portal_open_0", "portal_open_1",
		"item_0", "item_1", "item_2", "item_3",
		"tile_crumbling_0", "tile_crumbling_1", "tile_crumbling_2", "tile_crumbling_3",
		"tile_conveyor_0", "tile_conveyor_1", "tile_conveyor_2", "tile_conveyor_3",
		"tile_nasty_1", "tile_nasty_2",
		"guardian_robot_0", "guardian_robot_1", "guardian_robot_2", "guardian_robot_3",
		"guardian_penguin_0", "guardian_penguin_1", "guardian_penguin_2", "guardian_penguin_3",
		"guardian_creature_0", "guardian_creature_1", "guardian_creature_2", "guardian_creature_3",
		"guardian_phone_0", "guardian_phone_1", "guardian_phone_2", "guardian_phone_3",
		"guardian_reactor_0", "guardian_reactor_1", "guardian_reactor_2", "guardian_reactor_3",
		"guardian_v_0", "guardian_v_1", "guardian_v_2", "guardian_v_3",
		"boss_eugene_0", "boss_eugene_1",
		"boss_kong_0", "boss_kong_1", "boss_kong_2", "boss_kong_3",
		"boss_skylab_0", "boss_skylab_1", "boss_skylab_2", "boss_skylab_3",
		"ending_swordfish",
	]:
		_load_canvas_tex(stem)

func _build_backdrop_and_playfield() -> void:
	var bg := ColorRect.new()
	bg.color = Color(0.03, 0.035, 0.055)
	bg.size = Vector2(1920, 1080)
	add_child(bg)

	var mod := CanvasModulate.new()
	mod.color = Color(0.76, 0.78, 0.86)
	add_child(mod)

	# Framed cavern board
	var frame_bg := ColorRect.new()
	frame_bg.color = Color(0.05, 0.055, 0.09)
	frame_bg.position = BOARD_ORIGIN - Vector2(6, 6)
	frame_bg.size = BOARD_SIZE + Vector2(12, 12)
	add_child(frame_bg)

	_playfield_root = Node2D.new()
	_playfield_root.position = BOARD_ORIGIN
	add_child(_playfield_root)

	_tiles_layer = Node2D.new()
	_playfield_root.add_child(_tiles_layer)

	for r in range(MmConstants.GRID_ROWS):
		var row_nodes: Array = []
		for c in range(MmConstants.GRID_COLS):
			var sp := Sprite2D.new()
			sp.position = Vector2((c + 0.5) * HD_CELL, (r + 0.5) * HD_CELL)
			sp.scale = Vector2(0.25, 0.25)
			sp.visible = false
			_tiles_layer.add_child(sp)
			row_nodes.append(sp)
		_tile_sprites.append(row_nodes)

	_solar_beam_layer = Node2D.new()
	_playfield_root.add_child(_solar_beam_layer)

	_portal_sprite = Sprite2D.new()
	_portal_sprite.scale = Vector2(0.25, 0.25)
	_portal_sprite.z_index = 2
	_playfield_root.add_child(_portal_sprite)

	_portal_light = PointLight2D.new()
	_portal_light.texture = _create_radial_light_tex()
	_portal_light.texture_scale = 3.2
	_portal_light.energy = 0.6
	_portal_light.color = Color(0.3, 0.95, 1.0)
	_playfield_root.add_child(_portal_light)

	_willy_sprite = Sprite2D.new()
	_willy_sprite.scale = Vector2(0.25, 0.25)
	_willy_sprite.z_index = 4
	_playfield_root.add_child(_willy_sprite)

	_willy_light = PointLight2D.new()
	_willy_light.texture = _create_radial_light_tex()
	_willy_light.texture_scale = 3.6
	_willy_light.energy = 1.15
	_willy_light.color = Color(1.0, 0.94, 0.78)
	_willy_sprite.add_child(_willy_light)

func _create_radial_light_tex() -> GradientTexture2D:
	var grad := Gradient.new()
	grad.colors = PackedColorArray([Color(1, 1, 1, 1), Color(1, 1, 1, 0)])
	var tex := GradientTexture2D.new()
	tex.gradient = grad
	tex.width = 128
	tex.height = 128
	tex.fill = GradientTexture2D.FILL_RADIAL
	tex.fill_from = Vector2(0.5, 0.5)
	tex.fill_to = Vector2(0.5, 0.0)
	return tex

func _build_ui_layers() -> void:
	_ui_layer = CanvasLayer.new()
	add_child(_ui_layer)

	_crt_overlay = ColorRect.new()
	_crt_overlay.size = Vector2(1920, 1080)
	_crt_overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var crt_mat := ShaderMaterial.new()
	crt_mat.shader = load("res://core/shaders/crt_subtle.gdshader")
	_crt_overlay.material = crt_mat
	_crt_overlay.visible = false
	_ui_layer.add_child(_crt_overlay)

	# Bottom HUD Panel
	_hud_panel = Control.new()
	_hud_panel.position = Vector2(192, 840)
	_hud_panel.size = Vector2(1536, 200)
	_ui_layer.add_child(_hud_panel)

	var hud_bg := ColorRect.new()
	hud_bg.color = Color(0.06, 0.07, 0.11, 0.92)
	hud_bg.size = _hud_panel.size
	_hud_panel.add_child(hud_bg)

	_lbl_cavern = Label.new()
	_lbl_cavern.position = Vector2(24, 14)
	_lbl_cavern.add_theme_font_size_override("font_size", 32)
	_lbl_cavern.add_theme_color_override("font_color", Color(1.0, 0.88, 0.35))
	_hud_panel.add_child(_lbl_cavern)

	var air_lbl := Label.new()
	air_lbl.text = "AIR"
	air_lbl.position = Vector2(24, 72)
	air_lbl.add_theme_font_size_override("font_size", 24)
	air_lbl.add_theme_color_override("font_color", Color(0.7, 0.92, 1.0))
	_hud_panel.add_child(air_lbl)

	var air_bg := ColorRect.new()
	air_bg.position = Vector2(96, 74)
	air_bg.size = Vector2(1020, 26)
	air_bg.color = Color(0.14, 0.16, 0.24)
	_hud_panel.add_child(air_bg)

	_air_bar_fill = ColorRect.new()
	_air_bar_fill.position = Vector2(96, 74)
	_air_bar_fill.size = Vector2(1020, 26)
	_air_bar_fill.color = Color(0.25, 0.9, 0.55)
	_hud_panel.add_child(_air_bar_fill)

	_lbl_score = Label.new()
	_lbl_score.position = Vector2(24, 126)
	_lbl_score.add_theme_font_size_override("font_size", 28)
	_hud_panel.add_child(_lbl_score)

	_lbl_lives = Label.new()
	_lbl_lives.position = Vector2(1160, 126)
	_lbl_lives.add_theme_font_size_override("font_size", 28)
	_lbl_lives.add_theme_color_override("font_color", Color(0.45, 0.95, 0.85))
	_hud_panel.add_child(_lbl_lives)

	var hint := Label.new()
	hint.text = "[A/D or Arrows] Move   [Space/W] Jump   [R] Quick Reset   [Tab] Warp Room   [Esc] Pause & Options   [F3] CRT"
	hint.position = Vector2(24, 168)
	hint.add_theme_font_size_override("font_size", 18)
	hint.add_theme_color_override("font_color", Color(0.62, 0.68, 0.78))
	_hud_panel.add_child(hint)

	_build_title_overlay()
	_build_pause_overlay()
	_build_ending_overlay()

func _build_title_overlay() -> void:
	_title_overlay = ColorRect.new()
	_title_overlay.color = Color(0.03, 0.04, 0.08, 0.88)
	_title_overlay.size = Vector2(1920, 1080)
	_ui_layer.add_child(_title_overlay)

	var vbox := VBoxContainer.new()
	vbox.position = Vector2(560, 160)
	vbox.custom_minimum_size = Vector2(800, 560)
	vbox.add_theme_constant_override("separation", 22)
	_title_overlay.add_child(vbox)

	var title := Label.new()
	title.text = "MANIC MINER REIMAGINED"
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 60)
	title.add_theme_color_override("font_color", Color(1.0, 0.84, 0.25))
	vbox.add_child(title)

	var sub := Label.new()
	sub.text = "A 20-Cavern Orchestral & Blender 3D Homage to Matthew Smith's 1983 Classic"
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	sub.add_theme_font_size_override("font_size", 24)
	sub.add_theme_color_override("font_color", Color(0.72, 0.88, 1.0))
	vbox.add_child(sub)

	var btn_start := Button.new()
	btn_start.text = "START ADVENTURE (CAVERN 1)"
	btn_start.custom_minimum_size = Vector2(460, 64)
	btn_start.add_theme_font_size_override("font_size", 26)
	btn_start.pressed.connect(func(): _start_game(0))
	vbox.add_child(btn_start)

	var hbox_cav := HBoxContainer.new()
	hbox_cav.alignment = BoxContainer.ALIGNMENT_CENTER
	hbox_cav.add_theme_constant_override("separation", 16)
	vbox.add_child(hbox_cav)

	var lbl_c := Label.new()
	lbl_c.text = "Warp to Room:"
	lbl_c.add_theme_font_size_override("font_size", 24)
	hbox_cav.add_child(lbl_c)

	_title_warp_opt = OptionButton.new()
	_populate_cavern_options(_title_warp_opt)
	hbox_cav.add_child(_title_warp_opt)

	var btn_warp := Button.new()
	btn_warp.text = "WARP & PLAY"
	btn_warp.add_theme_font_size_override("font_size", 22)
	btn_warp.pressed.connect(func(): _start_game(_title_warp_opt.selected))
	hbox_cav.add_child(btn_warp)

	var btn_opts := Button.new()
	btn_opts.text = "PLAYABILITY & AUDIO OPTIONS"
	btn_opts.custom_minimum_size = Vector2(460, 56)
	btn_opts.add_theme_font_size_override("font_size", 22)
	btn_opts.pressed.connect(func(): _pause_overlay.visible = true)
	vbox.add_child(btn_opts)

	# Blue Danube Piano-Key Visualizer homage
	var piano_row := HBoxContainer.new()
	piano_row.position = Vector2(360, 860)
	piano_row.add_theme_constant_override("separation", 6)
	_title_overlay.add_child(piano_row)
	for _i in range(28):
		var key := ColorRect.new()
		key.custom_minimum_size = Vector2(38, 120)
		key.color = Color(0.88, 0.90, 0.96)
		piano_row.add_child(key)
		_piano_keys.append(key)

func _build_pause_overlay() -> void:
	_pause_overlay = ColorRect.new()
	_pause_overlay.color = Color(0.03, 0.04, 0.07, 0.92)
	_pause_overlay.size = Vector2(1920, 1080)
	_pause_overlay.visible = false
	_ui_layer.add_child(_pause_overlay)

	var vbox := VBoxContainer.new()
	vbox.position = Vector2(610, 140)
	vbox.custom_minimum_size = Vector2(700, 780)
	vbox.add_theme_constant_override("separation", 16)
	_pause_overlay.add_child(vbox)

	var hdr := Label.new()
	hdr.text = "SETTINGS & PLAYABILITY ENHANCEMENTS"
	hdr.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	hdr.add_theme_font_size_override("font_size", 36)
	hdr.add_theme_color_override("font_color", Color(1.0, 0.85, 0.3))
	vbox.add_child(hdr)

	var chk_inf := CheckButton.new()
	chk_inf.text = "Infinite Lives (Never Lose Progress)"
	chk_inf.button_pressed = _rules.infinite_lives
	chk_inf.toggled.connect(func(v: bool): _rules.infinite_lives = v)
	vbox.add_child(chk_inf)

	var chk_chk := CheckButton.new()
	chk_chk.text = "Cavern Checkpoints (Restart Current Cavern on 0 Lives)"
	chk_chk.button_pressed = _rules.cavern_checkpoints
	chk_chk.toggled.connect(func(v: bool): _rules.cavern_checkpoints = v)
	vbox.add_child(chk_chk)

	var chk_air := CheckButton.new()
	chk_air.text = "Relaxed Air Supply (More Time to Explore)"
	chk_air.button_pressed = _rules.air_drain_multiplier < 0.8
	chk_air.toggled.connect(func(v: bool): _rules.air_drain_multiplier = 0.65 if v else 1.0)
	vbox.add_child(chk_air)

	var chk_steer := CheckButton.new()
	chk_steer.text = "Mid-Air Fall Steering & Forgiving Hitboxes"
	chk_steer.button_pressed = _rules.midair_fall_steering
	chk_steer.toggled.connect(func(v: bool):
		_rules.midair_fall_steering = v
		_rules.hitbox_forgiveness_px = 2 if v else 0
		_rules.fatal_fall_ticks = 18 if v else 12
	)
	vbox.add_child(chk_steer)

	var chk_crt := CheckButton.new()
	chk_crt.text = "Subtle CRT Scanlines [F3]"
	chk_crt.button_pressed = false
	chk_crt.toggled.connect(func(v: bool): _crt_overlay.visible = v)
	vbox.add_child(chk_crt)

	var chk_beep := CheckButton.new()
	chk_beep.text = "Classic 1-Bit Beeper SFX (Instead of Orchestral SFX)"
	chk_beep.button_pressed = _audio.classic_beeper_sfx
	chk_beep.toggled.connect(func(v: bool): _audio.classic_beeper_sfx = v)
	vbox.add_child(chk_beep)

	var hbox_spd := HBoxContainer.new()
	hbox_spd.add_theme_constant_override("separation", 14)
	vbox.add_child(hbox_spd)
	var lbl_spd := Label.new()
	lbl_spd.text = "Game Speed:"
	lbl_spd.add_theme_font_size_override("font_size", 22)
	hbox_spd.add_child(lbl_spd)
	var opt_spd := OptionButton.new()
	opt_spd.add_item("Authentic (12.5 Hz — Original)", 4)
	opt_spd.add_item("Brisk (16.7 Hz)", 3)
	opt_spd.add_item("Fast (25 Hz)", 2)
	opt_spd.selected = 0
	opt_spd.item_selected.connect(func(idx: int):
		_sim_tick_divider = opt_spd.get_item_id(idx)
		_sim_sub_tick = 0
	)
	hbox_spd.add_child(opt_spd)

	var hbox_warp := HBoxContainer.new()
	hbox_warp.add_theme_constant_override("separation", 12)
	vbox.add_child(hbox_warp)
	var lbl_w := Label.new()
	lbl_w.text = "Warp to Room:"
	lbl_w.add_theme_font_size_override("font_size", 22)
	hbox_warp.add_child(lbl_w)
	_pause_warp_opt = OptionButton.new()
	_populate_cavern_options(_pause_warp_opt)
	hbox_warp.add_child(_pause_warp_opt)
	var btn_do_warp := Button.new()
	btn_do_warp.text = "WARP"
	btn_do_warp.add_theme_font_size_override("font_size", 20)
	btn_do_warp.pressed.connect(func():
		warp_to_room(_pause_warp_opt.selected)
		_pause_overlay.visible = false
	)
	hbox_warp.add_child(btn_do_warp)

	var btn_resume := Button.new()
	btn_resume.text = "RESUME / CLOSE"
	btn_resume.custom_minimum_size = Vector2(360, 56)
	btn_resume.add_theme_font_size_override("font_size", 24)
	btn_resume.pressed.connect(func():
		_pause_overlay.visible = false
		if _screen_state == ScreenState.PAUSED:
			_screen_state = ScreenState.PLAYING
	)
	vbox.add_child(btn_resume)

	var btn_title := Button.new()
	btn_title.text = "RETURN TO TITLE SCREEN"
	btn_title.custom_minimum_size = Vector2(360, 52)
	btn_title.add_theme_font_size_override("font_size", 22)
	btn_title.pressed.connect(func():
		_pause_overlay.visible = false
		_enter_title()
	)
	vbox.add_child(btn_title)

func _build_ending_overlay() -> void:
	_ending_overlay = ColorRect.new()
	_ending_overlay.color = Color(0.02, 0.03, 0.06, 0.92)
	_ending_overlay.size = Vector2(1920, 1080)
	_ending_overlay.visible = false
	_ui_layer.add_child(_ending_overlay)

	var vbox := VBoxContainer.new()
	vbox.position = Vector2(560, 260)
	vbox.custom_minimum_size = Vector2(800, 420)
	vbox.add_theme_constant_override("separation", 24)
	_ending_overlay.add_child(vbox)

	_lbl_ending_title = Label.new()
	_lbl_ending_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_lbl_ending_title.add_theme_font_size_override("font_size", 56)
	_lbl_ending_title.add_theme_color_override("font_color", Color(1.0, 0.85, 0.3))
	vbox.add_child(_lbl_ending_title)

	_lbl_ending_sub = Label.new()
	_lbl_ending_sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_lbl_ending_sub.add_theme_font_size_override("font_size", 28)
	vbox.add_child(_lbl_ending_sub)

	var btn_again := Button.new()
	btn_again.text = "RETURN TO TITLE"
	btn_again.custom_minimum_size = Vector2(400, 60)
	btn_again.add_theme_font_size_override("font_size", 24)
	btn_again.pressed.connect(func():
		_ending_overlay.visible = false
		_enter_title()
	)
	vbox.add_child(btn_again)

func _populate_cavern_options(opt: OptionButton) -> void:
	opt.clear()
	for i in range(_db.get_cavern_count()):
		var c := _db.get_cavern(i)
		opt.add_item("%02d: %s" % [i + 1, str(c.get("name", "Room %d" % (i + 1)))], i)

func warp_to_room(room_idx: int) -> void:
	_title_overlay.visible = false
	_ending_overlay.visible = false
	_screen_state = ScreenState.PLAYING
	_session.warp_to_cavern(room_idx)
	_rebuild_cavern_visuals()
	_audio.play_cavern_theme(_session.current_cavern_index, false)

func _enter_title() -> void:
	_screen_state = ScreenState.TITLE
	_title_overlay.visible = true
	_ending_overlay.visible = false
	_audio.play_music("blue_danube")

func _start_game(start_cavern: int) -> void:
	_title_overlay.visible = false
	_pause_overlay.visible = false
	_ending_overlay.visible = false
	_screen_state = ScreenState.PLAYING
	_session.start_new_game(start_cavern)
	_rebuild_cavern_visuals()
	_audio.play_cavern_theme(start_cavern, false)

func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause") or (event is InputEventKey and event.pressed and event.keycode == KEY_TAB):
		if _screen_state == ScreenState.PLAYING:
			_pause_warp_opt.selected = _session.current_cavern_index
			_screen_state = ScreenState.PAUSED
			_pause_overlay.visible = true
		elif _screen_state == ScreenState.PAUSED:
			_pause_overlay.visible = false
			_screen_state = ScreenState.PLAYING
	elif event.is_action_pressed("quick_restart") and _screen_state == ScreenState.PLAYING:
		_session.quick_restart_cavern()
		_rebuild_cavern_visuals()
	elif event is InputEventKey and event.pressed and event.keycode == KEY_F3:
		_crt_overlay.visible = not _crt_overlay.visible

func _physics_process(_delta: float) -> void:
	if _screen_state != ScreenState.PLAYING:
		return
	if Input.is_action_pressed("jump"):
		_jump_latched = true
	_sim_sub_tick += 1
	if _sim_sub_tick < _sim_tick_divider:
		return
	_sim_sub_tick = 0
	var inp := {
		"left": Input.is_action_pressed("move_left"),
		"right": Input.is_action_pressed("move_right"),
		"jump": _jump_latched or Input.is_action_pressed("jump"),
	}
	_jump_latched = false
	_session.step_tick(inp)
	_audio.play_cavern_theme(_session.current_cavern_index, (_session.air_remaining / maxf(1.0, _session.air_max)) < 0.25)

func _process(delta: float) -> void:
	_anim_clock += delta
	if _screen_state == ScreenState.TITLE:
		_animate_piano_keys()
	_sync_visuals(delta)

func _animate_piano_keys() -> void:
	var active_idx := int(_anim_clock * 6.0) % maxi(1, _piano_keys.size())
	var active_idx2 := (active_idx + 7) % maxi(1, _piano_keys.size())
	for i in range(_piano_keys.size()):
		if i == active_idx:
			_piano_keys[i].color = Color(0.3, 0.95, 1.0)
		elif i == active_idx2:
			_piano_keys[i].color = Color(1.0, 0.85, 0.3)
		else:
			_piano_keys[i].color = Color(0.88, 0.90, 0.96)

func _rebuild_cavern_visuals() -> void:
	var biome: String = str(_session.current_cavern.get("biome", "mine"))
	for r in range(MmConstants.GRID_ROWS):
		for c in range(MmConstants.GRID_COLS):
			var sp: Sprite2D = _tile_sprites[r][c]
			var t: String = str(_session.grid[r][c])
			if t == "empty" or t == "extra":
				sp.visible = false
			else:
				sp.visible = true
				sp.texture = _tile_texture(t, biome, 0)

	for sp in _item_sprites:
		sp.queue_free()
	_item_sprites.clear()
	for it in _session.items:
		var sp := Sprite2D.new()
		sp.position = Vector2((float(it["x"]) + 0.5) * HD_CELL, (float(it["y"]) + 0.5) * HD_CELL)
		sp.scale = Vector2(0.25, 0.25)
		sp.z_index = 2
		sp.texture = _load_canvas_tex("item_0")
		sp.material = _item_shader
		_playfield_root.add_child(sp)
		_item_sprites.append(sp)

	_portal_sprite.position = Vector2((_session.portal_pos.x + 1.0) * HD_CELL, (_session.portal_pos.y + 1.0) * HD_CELL)
	_portal_light.position = _portal_sprite.position

	for sp in _guardian_sprites:
		sp.queue_free()
	_guardian_sprites.clear()
	for _g in _session.guardians:
		var sp := Sprite2D.new()
		sp.scale = Vector2(0.25, 0.25)
		sp.z_index = 3
		_playfield_root.add_child(sp)
		_guardian_sprites.append(sp)

	_lbl_cavern.text = "CAVERN %02d/20: %s" % [_session.current_cavern_index + 1, str(_session.current_cavern.get("name", ""))]

func _tile_texture(t: String, biome: String, frame: int) -> CanvasTexture:
	match t:
		"floor":
			return _load_canvas_tex("tile_%s_floor" % biome)
		"wall":
			return _load_canvas_tex("tile_%s_wall" % biome)
		"crumbling":
			return _load_canvas_tex("tile_crumbling_%d" % clampi(frame, 0, 3))
		"conveyor":
			return _load_canvas_tex("tile_conveyor_%d" % (frame & 3))
		"nasty_1":
			return _load_canvas_tex("tile_nasty_1")
		"nasty_2":
			return _load_canvas_tex("tile_nasty_2")
		_:
			return _load_canvas_tex("tile_mine_floor")

func _sync_visuals(delta: float) -> void:
	if _shake_amp > 0.1:
		_shake_amp = lerpf(_shake_amp, 0.0, delta * 12.0)
		_playfield_root.position = BOARD_ORIGIN + Vector2(randf_range(-_shake_amp, _shake_amp), randf_range(-_shake_amp, _shake_amp))
	else:
		_playfield_root.position = BOARD_ORIGIN

	# Animate conveyors & crumbling tiles (flip_h shows exact conveyor direction)
	var conv_frame := int(_anim_clock * 10.0) & 3
	var conv_left := int(_session.conveyor.get("dir", 0)) == 0
	var biome: String = str(_session.current_cavern.get("biome", "mine"))
	for r in range(MmConstants.GRID_ROWS):
		for c in range(MmConstants.GRID_COLS):
			var t := str(_session.grid[r][c])
			if t == "conveyor":
				_tile_sprites[r][c].flip_h = conv_left
				_tile_sprites[r][c].texture = _tile_texture("conveyor", biome, conv_frame)
			else:
				_tile_sprites[r][c].flip_h = false
				if t == "empty":
					_tile_sprites[r][c].visible = false

	# Items
	var item_f := int(_anim_clock * 6.0) & 3
	for i in range(mini(_item_sprites.size(), _session.items.size())):
		_item_sprites[i].visible = not bool(_session.items[i]["collected"])
		_item_sprites[i].texture = _load_canvas_tex("item_%d" % item_f)

	# Portal
	if _session.portal_open:
		var pf := int(_anim_clock * 6.0) & 1
		_portal_sprite.texture = _load_canvas_tex("portal_open_%d" % pf)
		_portal_light.color = Color(0.25, 0.98, 1.0)
		_portal_light.energy = 1.45 + sin(_anim_clock * 6.0) * 0.35
	else:
		_portal_sprite.texture = _load_canvas_tex("portal_closed")
		_portal_light.color = Color(1.0, 0.25, 0.25)
		_portal_light.energy = 0.55

	# Willy (smoothly interpolated across the 12.5 Hz sim tick)
	var interp := clampf(float(_sim_sub_tick) / float(maxi(1, _sim_tick_divider)), 0.0, 1.0)
	var scale_px := HD_CELL / 8.0
	var wx := lerpf(float(_session.willy.prev_x_px), float(_session.willy.x_px), interp)
	var wy := lerpf(float(_session.willy.prev_y_px), float(_session.willy.y_px), interp)
	_willy_sprite.position = Vector2((wx + 8.0) * scale_px, (wy + 8.0) * scale_px + VISUAL_GROUND_OFFSET_PX)
	_willy_sprite.flip_h = _session.willy.facing < 0
	if _session.willy.airborne == 1:
		_willy_sprite.texture = _load_canvas_tex("willy_jump")
	elif _session.willy.airborne >= 2:
		_willy_sprite.texture = _load_canvas_tex("willy_fall")
	elif _session.willy.is_moving:
		_willy_sprite.texture = _load_canvas_tex("willy_walk_%d" % (_session.willy.anim_frame & 3))
	else:
		_willy_sprite.texture = _load_canvas_tex("willy_idle")

	# Guardians
	for i in range(mini(_guardian_sprites.size(), _session.guardians.size())):
		var g := _session.guardians[i]
		var sp := _guardian_sprites[i]
		sp.visible = g.alive
		var gx := lerpf(float(g.prev_x_px), float(g.x_px), interp)
		var gy := lerpf(float(g.prev_y_px), float(g.y_px), interp)
		var y_off := VISUAL_GROUND_OFFSET_PX if g.kind == MmGuardianSim.Kind.HORIZONTAL else 0.0
		sp.position = Vector2((gx + 8.0) * scale_px, (gy + 8.0) * scale_px + y_off)
		match g.kind:
			MmGuardianSim.Kind.HORIZONTAL:
				sp.flip_h = g.dir < 0
				sp.texture = _load_canvas_tex("%s_%d" % [_h_guardian_prefix(_session.current_cavern_index), g.frame & 3])
			MmGuardianSim.Kind.VERTICAL:
				sp.texture = _load_canvas_tex("guardian_v_%d" % (g.frame & 3))
			MmGuardianSim.Kind.EUGENE:
				sp.texture = _load_canvas_tex("boss_eugene_%d" % (g.frame & 1))
			MmGuardianSim.Kind.KONG:
				sp.texture = _load_canvas_tex("boss_kong_%d" % (g.frame & 3))
			MmGuardianSim.Kind.SKYLAB:
				sp.texture = _load_canvas_tex("boss_skylab_%d" % clampi(g.frame, 0, 3))

	# HUD
	var air_ratio := clampf(_session.air_remaining / maxf(1.0, _session.air_max), 0.0, 1.0)
	_air_bar_fill.size.x = 1020.0 * air_ratio
	_air_bar_fill.color = Color(0.95, 0.25, 0.25) if air_ratio < 0.25 else Color(0.25, 0.9, 0.55)
	_lbl_score.text = "SCORE: %06d     HIGH: %06d" % [_session.score, _session.high_score]
	_lbl_lives.text = "LIVES: ∞" if _rules.infinite_lives else ("LIVES: %d" % _session.lives)

func _on_cavern_loaded(_idx: int, _name: String) -> void:
	_rebuild_cavern_visuals()

func _on_item_collected(_idx: int, _score: int) -> void:
	_audio.play_sfx("item_collect")

func _on_portal_opened() -> void:
	_audio.play_sfx("portal_open")

func _on_willy_jumped(j_tick: int) -> void:
	if j_tick == 1:
		_audio.play_sfx("jump")

func _on_willy_died(_reason: String, _lives: int) -> void:
	_shake_amp = 10.0
	_audio.play_sfx("death")

func _on_cavern_cleared(_idx: int, _bonus: int) -> void:
	_audio.play_sfx("cavern_clear")

func _on_tile_crumbled(col: int, row: int, stage: int) -> void:
	if stage == 1:
		_audio.play_sfx("crumble")
	var biome: String = str(_session.current_cavern.get("biome", "mine"))
	if stage >= MmConstants.CRUMBLE_MAX_STAGE:
		_tile_sprites[row][col].visible = false
	else:
		_tile_sprites[row][col].texture = _tile_texture("crumbling", biome, mini(3, stage / 2))

func _on_extra_life(_lives: int) -> void:
	_audio.play_sfx("extra_life")

func _on_game_over(final_score: int) -> void:
	_screen_state = ScreenState.GAME_OVER
	_lbl_ending_title.text = "GAME OVER"
	_lbl_ending_sub.text = "Final Score: %06d" % final_score
	_ending_overlay.visible = true

func _h_guardian_prefix(cavern_idx: int) -> String:
	match cavern_idx:
		1:
			return "guardian_penguin"
		2:
			return "guardian_creature"
		8, 17:
			return "guardian_v"
		9, 10, 14, 15:
			return "guardian_phone"
		18, 19:
			return "guardian_reactor"
		_:
			return "guardian_robot"

func _on_victory(final_score: int) -> void:
	_screen_state = ScreenState.VICTORY
	_lbl_ending_title.text = "THE FINAL BARRIER CONQUERED!"
	_lbl_ending_sub.text = "Congratulations! Final Score: %06d" % final_score
	_ending_overlay.visible = true
