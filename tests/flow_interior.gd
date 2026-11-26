extends SceneTree
## Uji alur (headless): kampung → tekan F di pintu rumah ketua → ruang tamu → keluar pintu → kampung.
##   godot --headless --path . -s res://tests/flow_interior.gd

var _failed := 0


func _initialize() -> void:
	change_scene_to_file(SceneRouter.KAMPUNG)
	await _frames(5)
	_expect(current_scene.name == "Kampung", "mulai di Kampung (spawn depan kantor)")

	var layout: Dictionary = current_scene.call("load_layout", "res://data/maps/kampung_sukamaju.json")
	var ketua: Dictionary = (layout["buildings"] as Array).filter(
		func(b: Dictionary) -> bool: return b["id"] == "RumahKetua")[0]
	var door := Vector3(ketua["door"][0], ketua["door"][1] + 0.05, ketua["door"][2])

	var player := current_scene.get_node("Player") as Player
	player.global_position = door
	await _physics(6)
	var prompt := current_scene.get_node("HUD/Prompt") as Label
	_expect(prompt.visible and prompt.text.begins_with("[F] Masuk"), "prompt muncul: '%s'" % prompt.text)

	_press(&"interact")
	await _frames(5)
	_expect(current_scene.name == "RuangTamu", "masuk ke RuangTamu")

	player = current_scene.get_node("Player") as Player
	var exit_area := current_scene.get_node("ExitArea") as Area3D
	player.global_position = exit_area.global_position + Vector3(0.3, -0.95, 0)
	await _physics(8)
	await _frames(5)
	_expect(current_scene.name == "Kampung", "keluar kembali ke Kampung")
	player = current_scene.get_node("Player") as Player
	var dist := Vector2(player.global_position.x, player.global_position.z).distance_to(Vector2(door.x, door.z))
	_expect(dist < 1.5, "muncul di depan pintu rumah ketua (jarak %.2f m)" % dist)

	# naik undakan: jalan dari halaman ke teras (lantai teras 0.26 m)
	player.global_position = door
	var yaw := float(ketua["facing_yaw"])
	var world_dir := Vector3(sin(yaw), 0.0, cos(yaw))
	var local := world_dir.rotated(Vector3.UP, -deg_to_rad(player.camera_yaw_deg))
	player.move_override = Vector2(local.x, local.z)
	await _physics(70)
	player.move_override = Vector2.ZERO
	await _physics(10)
	_expect(player.global_position.y > 0.2, "naik ke teras (y = %.2f m)" % player.global_position.y)
	_expect(player.global_position.y < 0.4, "tidak menembus/terlempar (y = %.2f m)" % player.global_position.y)

	print("FLOW %s (%d gagal)" % ["OK" if _failed == 0 else "FAILED", _failed])
	quit(1 if _failed > 0 else 0)


func _press(action: StringName) -> void:
	var ev := InputEventAction.new()
	ev.action = action
	ev.pressed = true
	root.push_input(ev)


func _expect(cond: bool, msg: String) -> void:
	if cond:
		print("  ok   ", msg)
	else:
		_failed += 1
		printerr("  FAIL ", msg)


func _frames(n: int) -> void:
	for i in n:
		await process_frame


func _physics(n: int) -> void:
	for i in n:
		await physics_frame
