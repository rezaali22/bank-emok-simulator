extends SceneTree
## Ambil screenshot RoomTest (butuh jendela, bukan headless):
##   godot --path . -s res://tests/capture_room.gd -- <folder_output>
## Menghasilkan godot_room_test_idle.png dan godot_room_test_sit.png.

func _initialize() -> void:
	var out_dir: String = OS.get_cmdline_user_args()[0] if OS.get_cmdline_user_args().size() > 0 else "user://"
	var scene: Node = (load("res://scenes/dev/RoomTest.tscn") as PackedScene).instantiate()
	root.add_child(scene)
	await _frames(2)
	var player := scene.get_node("Player") as Player
	player.global_position = Vector3(0.3, 0.05, -0.62)
	player.rotation.y = 0.0  # menghadap +Z (ke meja / kamera)
	await _frames(45)
	_shot(out_dir.path_join("godot_room_test_idle.png"))
	player.is_sitting = true
	await _frames(45)
	_shot(out_dir.path_join("godot_room_test_sit.png"))
	quit()


func _frames(n: int) -> void:
	for i in n:
		await process_frame


func _shot(path: String) -> void:
	root.get_viewport().get_texture().get_image().save_png(path)
	print("saved ", path)
