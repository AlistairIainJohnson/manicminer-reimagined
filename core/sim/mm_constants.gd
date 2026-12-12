class_name MmConstants
extends RefCounted

const GRID_COLS: int = 32
const GRID_ROWS: int = 16
const CELL_PX: int = 8
const PLAYFIELD_W: int = 256
const PLAYFIELD_H: int = 128

const WILLY_W: int = 10
const WILLY_H: int = 16
const MOVE_PX_PER_TICK: int = 2
const FALL_PX_PER_TICK: int = 4
const CRUMBLE_MAX_STAGE: int = 8
const EXTRA_LIFE_SCORE: int = 10000
const ITEM_SCORE: int = 100

# Exact 18-tick ZX Spectrum jump arc pixel deltas (cumulative peak -20 px, returns to 0)
const JUMP_DELTAS: Array[int] = [
	-4, -4, -3, -3, -2, -2, -1, -1, 0,
	0, 1, 1, 2, 2, 3, 3, 4, 4
]

class GameplayRules extends RefCounted:
	var infinite_lives: bool = false
	var starting_lives: int = 5
	var cavern_checkpoints: bool = true
	var hitbox_forgiveness_px: int = 2
	var fatal_fall_ticks: int = 18
	var air_drain_multiplier: float = 0.65
	var midair_fall_steering: bool = true
	var allow_conveyor_counter: bool = true
	var fix_classic_quirks: bool = true
	var classic_beeper_audio: bool = false

	static func reimagined_preset() -> GameplayRules:
		return GameplayRules.new()

	static func classic_preset() -> GameplayRules:
		var r := GameplayRules.new()
		r.infinite_lives = false
		r.starting_lives = 3
		r.cavern_checkpoints = false
		r.hitbox_forgiveness_px = 0
		r.fatal_fall_ticks = 12
		r.air_drain_multiplier = 1.0
		r.midair_fall_steering = false
		r.allow_conveyor_counter = false
		r.fix_classic_quirks = false
		return r
