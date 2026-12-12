class_name MmGuardianSim
extends RefCounted

enum Kind { HORIZONTAL, VERTICAL, EUGENE, KONG, SKYLAB }

var kind: int = Kind.HORIZONTAL
var x_px: int = 0
var y_px: int = 0
var prev_x_px: int = 0
var prev_y_px: int = 0
var min_px: int = 0
var max_px: int = 0
var dir: int = 1 # 1 = right/down, -1 = left/up
var vel: int = 2
var slow: bool = false
var bidirectional: bool = true
var frame: int = 0
var state: int = 0 # For Skylab disintegration (0=falling, 1..7=exploding) or Kong (0=standing, 1=falling, 2=fallen)
var alive: bool = true
var attr: int = 0
var _tick_accum: int = 0

static func from_horizontal(data: Dictionary) -> MmGuardianSim:
	var g := MmGuardianSim.new()
	g.kind = Kind.HORIZONTAL
	g.x_px = int(data.get("x", 0)) * MmConstants.CELL_PX
	g.y_px = int(data.get("y", 0)) * MmConstants.CELL_PX
	g.prev_x_px = g.x_px
	g.prev_y_px = g.y_px
	g.min_px = int(data.get("min_x", 0)) * MmConstants.CELL_PX
	g.max_px = int(data.get("max_x", 30)) * MmConstants.CELL_PX
	g.dir = -1 if str(data.get("dir", "right")) == "left" else 1
	g.vel = MmConstants.MOVE_PX_PER_TICK
	g.slow = bool(data.get("slow", false))
	g.bidirectional = bool(data.get("bidirectional", true))
	g.frame = int(data.get("frame", 0)) & 3
	g.attr = int(data.get("attr", 0))
	return g

static func from_vertical(data: Dictionary, is_skylab: bool = false) -> MmGuardianSim:
	var g := MmGuardianSim.new()
	g.kind = Kind.SKYLAB if is_skylab else Kind.VERTICAL
	g.x_px = int(data.get("x", 0)) * MmConstants.CELL_PX
	g.y_px = int(data.get("y_px", 0))
	g.prev_x_px = g.x_px
	g.prev_y_px = g.y_px
	g.min_px = int(data.get("min_y_px", 0))
	g.max_px = int(data.get("max_y_px", 112))
	g.vel = int(data.get("vel", 2))
	g.dir = -1 if g.vel < 0 else 1
	g.frame = int(data.get("frame", 0)) & 3
	g.attr = int(data.get("attr", 0))
	return g

static func create_eugene() -> MmGuardianSim:
	var g := MmGuardianSim.new()
	g.kind = Kind.EUGENE
	g.x_px = 15 * MmConstants.CELL_PX
	g.y_px = 8
	g.prev_x_px = g.x_px
	g.prev_y_px = g.y_px
	g.min_px = 8
	g.max_px = 88
	g.vel = 1
	g.dir = 1
	return g

static func create_kong() -> MmGuardianSim:
	var g := MmGuardianSim.new()
	g.kind = Kind.KONG
	g.x_px = 15 * MmConstants.CELL_PX
	g.y_px = 0
	g.prev_x_px = g.x_px
	g.prev_y_px = g.y_px
	g.min_px = 0
	g.max_px = 104
	g.state = 0
	return g

func step(all_items_collected: bool, kong_switches_flipped: bool) -> void:
	prev_x_px = x_px
	prev_y_px = y_px
	_tick_accum += 1

	match kind:
		Kind.HORIZONTAL:
			if slow and (_tick_accum & 1) == 1:
				return
			x_px += dir * vel
			if x_px >= max_px:
				x_px = max_px
				dir = -1
			elif x_px <= min_px:
				x_px = min_px
				dir = 1
			frame = (frame + 1) & 3

		Kind.VERTICAL:
			frame = (frame + 1) & 3
			y_px += vel
			if y_px < min_px:
				y_px = min_px
				vel = absi(vel)
			elif y_px >= max_px:
				y_px = max_px
				vel = -absi(vel)

		Kind.EUGENE:
			if all_items_collected:
				if y_px < max_px:
					y_px += 1
				frame = (_tick_accum >> 2) & 3
			else:
				y_px += vel
				if y_px <= min_px:
					y_px = min_px
					vel = 1
				elif y_px >= max_px - 8:
					y_px = max_px - 8
					vel = -1

		Kind.KONG:
			if state == 0:
				frame = (_tick_accum >> 3) & 1
				if kong_switches_flipped:
					state = 1
			elif state == 1:
				y_px += 4
				frame = 2 + ((_tick_accum >> 2) & 1)
				if y_px >= max_px:
					y_px = max_px
					state = 2
					alive = false

		Kind.SKYLAB:
			if state == 0:
				y_px += maxi(1, absi(vel))
				if y_px >= max_px:
					y_px = max_px
					state = 1
					frame = 1
			else:
				if (_tick_accum & 1) == 0:
					state += 1
					frame = mini(7, state)
					if state > 7:
						state = 0
						frame = 0
						y_px = min_px

func get_rect(forgiveness_px: int = 0) -> Rect2i:
	var inset: int = 2 + forgiveness_px
	return Rect2i(x_px + inset, y_px + inset, maxi(4, 16 - inset * 2), maxi(4, 16 - inset * 2))
