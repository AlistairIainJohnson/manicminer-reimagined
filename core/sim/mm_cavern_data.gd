class_name MmCavernData
extends RefCounted

var _caverns: Array[Dictionary] = []

func load_from_file(path: String = "res://data/caverns.json") -> bool:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return false
	var parsed: Variant = JSON.parse_string(f.get_as_text())
	if typeof(parsed) != TYPE_DICTIONARY:
		return false
	var raw_list: Variant = parsed.get("caverns", [])
	if typeof(raw_list) != TYPE_ARRAY:
		return false
	_caverns.clear()
	for entry in raw_list:
		if typeof(entry) == TYPE_DICTIONARY:
			_caverns.append(entry)
	return _caverns.size() == 20

func get_cavern_count() -> int:
	return _caverns.size()

func get_cavern(index: int) -> Dictionary:
	if index < 0 or index >= _caverns.size():
		return {}
	return _caverns[index]
