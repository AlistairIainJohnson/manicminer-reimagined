extends GutTest

var db: MmCavernData

func before_all() -> void:
	db = MmCavernData.new()
	assert_true(db.load_from_file("res://data/caverns.json"), "Should load 20 caverns")

func test_all_20_caverns_loaded() -> void:
	assert_eq(db.get_cavern_count(), 20)
	assert_eq(db.get_cavern(0).get("name"), "Central Cavern")
	assert_eq(db.get_cavern(8).get("name"), "Wacky Amoebatrons")
	assert_eq(db.get_cavern(19).get("name"), "The Final Barrier")

func test_exact_18_tick_jump_arc() -> void:
	var session := MmGameSession.new(db)
	session.start_new_game(0)
	var start_y: int = session.willy.y_px
	var min_y: int = start_y

	# Trigger jump on tick 1
	session.step_tick({"left": false, "right": false, "jump": true})
	for i in range(18):
		min_y = mini(min_y, session.willy.y_px)
		session.step_tick({"left": false, "right": false, "jump": false})

	assert_eq(start_y - min_y, 20, "Peak jump height must be exactly 20 px")
	assert_eq(session.willy.y_px, start_y, "Willy must land back at start_y after 18 ticks")
	assert_eq(session.willy.airborne, 0, "Willy must be grounded after landing")

func test_crumbling_floor_collapses_after_8_ticks() -> void:
	var session := MmGameSession.new(db)
	session.start_new_game(0)
	# Place Willy on a crumbling cell in Central Cavern (row 12, col 23..27 are crumbling)
	session.willy.x_px = 24 * 8
	session.willy.y_px = 10 * 8 # feet at row 12
	assert_eq(session.grid[12][24], "crumbling")

	for _i in range(8):
		session.step_tick({"left": false, "right": false, "jump": false})

	assert_eq(session.grid[12][24], "empty", "Crumbling floor should disappear after 8 ticks")

func test_infinite_lives_and_extra_life() -> void:
	var rules := MmConstants.GameplayRules.reimagined_preset()
	rules.infinite_lives = true
	var session := MmGameSession.new(db, rules)
	session.start_new_game(0)
	var init_lives := session.lives

	session._kill_willy("guardian")
	assert_eq(session.lives, init_lives, "Infinite lives should not decrement")
	assert_false(session.is_game_over)

	session._add_score(10000)
	assert_eq(session.lives, init_lives + 1, "10,000 points should award an extra life")

func test_classic_preset_game_over() -> void:
	var rules := MmConstants.GameplayRules.classic_preset()
	var session := MmGameSession.new(db, rules)
	session.start_new_game(0)
	assert_eq(session.lives, 3)

	for _i in range(3):
		session.willy.alive = true
		session._kill_willy("nasty")

	assert_true(session.is_game_over, "Classic preset should trigger Game Over after 3 deaths")

func test_portal_opens_when_items_collected() -> void:
	var session := MmGameSession.new(db)
	session.start_new_game(0)
	assert_false(session.portal_open)

	# Move Willy over each item in Central Cavern
	for it in session.items:
		session.willy.x_px = int(it["x"]) * 8 - 4
		session.willy.y_px = int(it["y"]) * 8
		session._check_items_and_switches()

	assert_true(session.portal_open, "Portal should open once all items are collected")
	assert_eq(session.score, 500, "5 items * 100 pts = 500")

func test_warp_to_cavern() -> void:
	var session := MmGameSession.new(db)
	session.start_new_game(0)
	session.warp_to_cavern(13)
	assert_eq(session.current_cavern_index, 13)
	assert_eq(session.current_cavern.get("name"), "Skylab Landing Bay")
	session.warp_to_cavern(19)
	assert_eq(session.current_cavern_index, 19)
	assert_eq(session.current_cavern.get("name"), "The Final Barrier")
