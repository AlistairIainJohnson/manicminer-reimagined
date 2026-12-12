class_name MmWillySim
extends RefCounted

var x_px: int = 0
var y_px: int = 0
var prev_x_px: int = 0
var prev_y_px: int = 0
var facing: int = 1 # 1 = right, -1 = left
var anim_frame: int = 0
var is_moving: bool = false
var airborne: int = 0 # 0 = grounded, 1 = jumping, 2 = falling
var jump_tick: int = 0
var fall_ticks: int = 0
var alive: bool = true

func reset_from_cavern(cavern: Dictionary) -> void:
	var ws: Dictionary = cavern.get("willy_start", {})
	x_px = int(ws.get("x_cell", 2)) * MmConstants.CELL_PX
	y_px = int(ws.get("y_2x", 208)) >> 1
	prev_x_px = x_px
	prev_y_px = y_px
	facing = -1 if str(ws.get("facing", "right")) == "left" else 1
	anim_frame = int(ws.get("frame", 0)) & 3
	is_moving = false
	airborne = 0
	jump_tick = 0
	fall_ticks = 0
	alive = true

func get_rect(forgiveness_px: int = 0) -> Rect2i:
	var inset_x: int = 3 + forgiveness_px
	var inset_y: int = forgiveness_px
	return Rect2i(
		x_px + inset_x,
		y_px + inset_y,
		maxi(2, 16 - inset_x * 2),
		maxi(4, MmConstants.WILLY_H - inset_y * 2)
	)
