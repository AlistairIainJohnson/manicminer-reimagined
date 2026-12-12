class_name MmAudioManager
extends Node

var _music_a: AudioStreamPlayer
var _music_b: AudioStreamPlayer
var _active_is_a: bool = true
var _sfx_players: Array[AudioStreamPlayer] = []
var _sfx_cursor: int = 0

var _music_streams: Dictionary = {}
var _sfx_streams: Dictionary = {}
var _current_track: String = ""

var music_volume_db: float = -4.0
var sfx_volume_db: float = -2.0
var muted: bool = false
var classic_beeper_sfx: bool = false

func _ready() -> void:
	_music_a = AudioStreamPlayer.new()
	_music_b = AudioStreamPlayer.new()
	add_child(_music_a)
	add_child(_music_b)
	for _i in range(6):
		var sp := AudioStreamPlayer.new()
		add_child(sp)
		_sfx_players.append(sp)

	_load_streams()

func _load_streams() -> void:
	var music_names := [
		"blue_danube",
		"mountain_king_var1",
		"mountain_king_var2",
		"mountain_king_var3",
		"mountain_king_var4",
		"mountain_king_climax",
	]
	for m in music_names:
		var p := "res://assets/audio/music/%s.wav" % m
		if ResourceLoader.exists(p):
			var st := load(p) as AudioStreamWAV
			if st != null:
				st.loop_mode = AudioStreamWAV.LOOP_FORWARD
				st.loop_end = int(st.get_length() * st.mix_rate)
				_music_streams[m] = st

	var sfx_names := [
		"jump", "item_collect", "crumble",
		"portal_open", "cavern_clear", "death", "extra_life"
	]
	for s in sfx_names:
		var p := "res://assets/audio/sfx/%s.wav" % s
		if ResourceLoader.exists(p):
			var st := load(p)
			if st != null:
				_sfx_streams[s] = st

func play_music(track_name: String, fade_sec: float = 0.6) -> void:
	if track_name == _current_track:
		return
	if not _music_streams.has(track_name):
		return
	_current_track = track_name

	var incoming := _music_b if _active_is_a else _music_a
	var outgoing := _music_a if _active_is_a else _music_b
	_active_is_a = not _active_is_a

	incoming.stream = _music_streams[track_name]
	incoming.volume_db = -40.0 if not muted else -80.0
	incoming.play()

	var target_db := -80.0 if muted else music_volume_db
	var tw := create_tween()
	tw.set_parallel(true)
	tw.tween_property(incoming, "volume_db", target_db, fade_sec)
	if outgoing.playing:
		tw.tween_property(outgoing, "volume_db", -45.0, fade_sec)
		tw.chain().tween_callback(outgoing.stop)

func play_cavern_theme(cavern_idx: int, low_air: bool) -> void:
	if low_air:
		play_music("mountain_king_climax", 0.35)
		return
	var tier := clampi((cavern_idx / 5) + 1, 1, 4)
	play_music("mountain_king_var%d" % tier, 0.7)

func play_sfx(cue_name: String) -> void:
	if muted:
		return
	if classic_beeper_sfx:
		_play_beeper_cue(cue_name)
		return
	if not _sfx_streams.has(cue_name):
		return
	var p := _sfx_players[_sfx_cursor]
	_sfx_cursor = (_sfx_cursor + 1) % _sfx_players.size()
	p.stream = _sfx_streams[cue_name]
	p.volume_db = sfx_volume_db
	p.play()

func _play_beeper_cue(cue_name: String) -> void:
	var freq := 440.0
	var dur := 0.08
	match cue_name:
		"jump":
			freq = 580.0
			dur = 0.06
		"item_collect":
			freq = 980.0
			dur = 0.12
		"portal_open":
			freq = 780.0
			dur = 0.25
		"death":
			freq = 130.0
			dur = 0.28
		_:
			freq = 330.0
			dur = 0.06
	var sr := 22050
	var count := int(dur * float(sr))
	var half_period := maxi(1, int(float(sr) / (freq * 2.0)))
	var pcm := PackedByteArray()
	for i in range(count):
		var val := 7000 if ((i / half_period) & 1) == 0 else -7000
		pcm.append(val & 0xFF)
		pcm.append((val >> 8) & 0xFF)
	var wav := AudioStreamWAV.new()
	wav.format = AudioStreamWAV.FORMAT_16_BITS
	wav.mix_rate = sr
	wav.data = pcm
	var p := _sfx_players[_sfx_cursor]
	_sfx_cursor = (_sfx_cursor + 1) % _sfx_players.size()
	p.stream = wav
	p.volume_db = sfx_volume_db - 4.0
	p.play()

func set_muted(m: bool) -> void:
	muted = m
	var target := -80.0 if muted else music_volume_db
	_music_a.volume_db = target
	_music_b.volume_db = target
