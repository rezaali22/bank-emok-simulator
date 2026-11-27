extends SceneTree
## Screenshot open world kampung (butuh jendela):
##   godot --path . -s res://tests/capture_kampung.gd -- <folder_output>
## Menghasilkan godot_kampung_*.png (isometrik, orang ketiga, cek bayangan di dinding) + log FPS.

var _out: String
var _world: Node
var _cam: IsoCamera
var _player: Player


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	_out = args[0] if args.size() > 0 else "user://"
	_world = (load("res://scenes/world/Kampung.tscn") as PackedScene).instantiate()
	root.add_child(_world)
	_cam = _world.get_node("IsoCamera") as IsoCamera
	_player = _world.get_node("Player") as Player
	var layout: Dictionary = _world.call("load_layout", "res://data/maps/kampung_sukamaju.json")
	var by_id := {}
	for b: Dictionary in layout["buildings"]:
		by_id[b["id"]] = b

	await _frames(60)  # SDFGI & bayangan stabil
	await _shot("godot_kampung_spawn.png")

	_cam.zoom = 40.0
	_cam._apply()
	await _frames(30)
	await _shot("godot_kampung_wide.png")

	_teleport(by_id["RumahKetua"]["door"])
	_cam.zoom = 14.0
	_cam._apply()
	_cam.snap()
	await _frames(30)
	await _shot("godot_kampung_rumah_ketua.png")
	var prompt := _world.get_node("HUD/Prompt") as Label
	print("prompt: ", prompt.text if prompt.visible else "(tersembunyi)")

	# cek bayangan: pemain menempel di dinding samping rumah (kasus laporan bug)
	var h: Dictionary = by_id["Rumah_05"]
	var yaw := float(h["facing_yaw"])
	var fwd := Vector3(sin(yaw), 0.0, cos(yaw))
	var side := fwd.cross(Vector3.UP).normalized()
	_teleport(h["door"])
	_player.global_position += fwd * 3.2 + side * 4.0
	_player.move_override = Vector2.ZERO
	_walk_towards(-side, 60)
	await _physics(60)
	_player.move_override = Vector2.ZERO
	_cam.zoom = 5.0
	_cam._apply()
	_cam.snap()
	await _frames(30)
	await _shot("godot_shadow_wall.png")

	# bayangan di tempat terbuka (lapangan): harus menyambung dari kaki ke tanah
	_teleport(by_id["Lapangan"]["door"])
	_player.global_position += Vector3(-3.0, 0.0, 2.0)
	await _physics(5)
	_cam.zoom = 5.0
	_cam._apply()
	_cam.snap()
	await _frames(30)
	await _shot("godot_shadow_open.png")

	# kamera orang ketiga, mirip sudut gambar referensi
	_teleport(layout["spawn"]["position"])
	_player.rotation.y = float(layout["spawn"]["yaw"])
	_cam.yaw_deg = rad_to_deg(float(layout["spawn"]["yaw"])) + 180.0
	_cam.set_mode(IsoCamera.Mode.THIRD_PERSON)
	await _frames(40)
	await _shot("godot_kampung_tps_kantor.png")

	_teleport(by_id["Masjid"]["door"])
	_player.global_position += Vector3(6.0, 0.0, 0.0)
	_cam.yaw_deg = 90.0
	_cam.tp_pitch_deg = 8.0
	_cam._apply()
	_cam.snap()
	await _frames(40)
	await _shot("godot_kampung_tps_masjid.png")

	# jendela dari dekat: berdiri di halaman menghadap fasad rumah (kaca, gorden, ruangan di balik kaca)
	var rumah: Dictionary = by_id["Rumah_07"]
	var fy := float(rumah["facing_yaw"])
	_teleport(rumah["door"])
	_player.global_position += Vector3(sin(fy), 0.0, cos(fy)) * 0.4
	_player.rotation.y = fy
	_cam.yaw_deg = rad_to_deg(fy) + 180.0
	_cam.tp_pitch_deg = 6.0
	_cam._apply()
	_cam.snap()
	await _frames(40)
	await _shot("godot_kampung_jendela.png")

	# pohon dari dekat (isometrik, zoom dekat) di kebun kelapa dekat sungai
	_cam.set_mode(IsoCamera.Mode.ISO)
	_teleport(by_id["Masjid"]["door"])
	_player.global_position += Vector3(9.0, 0.0, -2.0)
	_cam.zoom = 7.0
	_cam._apply()
	_cam.snap()
	await _frames(40)
	await _shot("godot_kampung_pohon.png")

	# taman depan rumah dilihat dari teras: bedeng bunga di balik pagar, semak, rumput di luar pagar
	_cam.set_mode(IsoCamera.Mode.THIRD_PERSON)
	_teleport(rumah["door"])
	_player.rotation.y = fy + PI
	_cam.yaw_deg = rad_to_deg(fy) + 35.0
	_cam.tp_pitch_deg = 24.0
	_cam.tp_distance = 3.0
	_cam._apply()
	_cam.snap()
	await _frames(40)
	await _shot("godot_kampung_taman.png")
	quit()


func _teleport(p: Array) -> void:
	_player.global_position = Vector3(p[0], p[1] + 0.1, p[2])
	_player.respawn_position = _player.global_position


func _walk_towards(world_dir: Vector3, _frames_n: int) -> void:
	var local := world_dir.rotated(Vector3.UP, -deg_to_rad(_player.camera_yaw_deg))
	_player.move_override = Vector2(local.x, local.z).normalized()


func _frames(n: int) -> void:
	for i in n:
		await process_frame


func _physics(n: int) -> void:
	for i in n:
		await physics_frame


func _shot(name: String) -> void:
	await process_frame
	var path := _out.path_join(name)
	root.get_viewport().get_texture().get_image().save_png(path)
	print("saved %s  (fps %d)" % [path.get_file(), Engine.get_frames_per_second()])
