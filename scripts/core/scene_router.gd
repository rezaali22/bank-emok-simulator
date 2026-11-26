class_name SceneRouter
extends RefCounted
## Perpindahan scene + titik spawn. Static agar bisa dipakai tanpa autoload
## (juga aman di script test headless). Nanti bisa ditambah transisi fade.

const KAMPUNG := "res://scenes/world/Kampung.tscn"

## ID titik spawn tujuan (mis. id bangunan di layout peta). Kosong = spawn default.
static var spawn_id: String = ""


static func goto(tree: SceneTree, path: String, spawn: String = "") -> void:
	spawn_id = spawn
	tree.change_scene_to_file.call_deferred(path)


static func take_spawn() -> String:
	var s := spawn_id
	spawn_id = ""
	return s
