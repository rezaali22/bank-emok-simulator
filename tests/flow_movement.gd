extends SceneTree
## Uji gerak pemain & kamera scroll (headless):
##   godot --headless --path . -s res://tests/flow_movement.gd
## Inersia (percepatan/pengereman), berbalik tanpa meluncur mundur, lari + animasi, scroll ganti mode kamera.

var _failed := 0


func _initialize() -> void:
	change_scene_to_file(SceneRouter.KAMPUNG)
	await _frames(5)
	var player := current_scene.get_node("Player") as Player
	var cam := current_scene.get_node("IsoCamera") as IsoCamera
	var layout: Dictionary = current_scene.call("load_layout", "res://data/maps/kampung_sukamaju.json")
	# lapangan: ruang terbuka, tanpa dinding di dekatnya
	var lap: Dictionary = (layout["buildings"] as Array).filter(
		func(b: Dictionary) -> bool: return b["id"] == "Lapangan")[0]
	var ground := float(lap["door"][1])
	player.teleport(Vector3(lap["door"][0], ground + 0.1, lap["door"][2]))
	await _physics(60)
	# badan fisik: pegas kaki menahan setinggi berdiri, tidak terguling, tidak hanyut saat diam
	var y0 := player.global_position.y
	var x0 := player.global_position
	await _physics(30)
	_expect(player.grounded, "berpijak di tanah (pegas kaki)")
	_expect(absf(player.global_position.y - ground) < 0.04, "kaki di permukaan tanah (selisih %.3f m)" % (player.global_position.y - ground))
	_expect(absf(player.global_position.y - y0) < 0.005, "tidak memantul saat diam")
	_expect(player.global_position.distance_to(x0) < 0.01, "tidak hanyut saat diam")
	_expect(absf(player.rotation.x) < 0.001 and absf(player.rotation.z) < 0.001, "tidak terguling (rotasi X/Z terkunci)")

	var local := _local_dir(player, Vector3(sin(player.rotation.y), 0.0, cos(player.rotation.y)))
	player.move_override = local
	await _physics(6)
	var s0 := _hspeed(player)
	_expect(s0 > 0.05 and s0 < player.walk_speed * 0.8, "mulai jalan bertahap (%.2f m/s setelah 0.1 s)" % s0)
	await _physics(60)
	var s1 := _hspeed(player)
	_expect(absf(s1 - player.walk_speed) < 0.1, "mencapai laju jalan (%.2f m/s)" % s1)
	_expect(_anim(player) == &"Walk", "animasi Walk saat jalan (%s)" % _anim(player))

	# belok 90° sambil jalan: melengkung & tetap melangkah, bukan berhenti lalu patah
	player.move_override = Vector2(-local.y, local.x)
	var min_speed := 99.0
	var max_rate := 0.0
	var max_turn_accel := 0.0
	var prev_yaw := player.rotation.y
	var prev_rate := 0.0
	for i in 90:
		await physics_frame
		min_speed = minf(min_speed, _hspeed(player))
		var rate := wrapf(player.rotation.y - prev_yaw, -PI, PI) * 60.0
		max_rate = maxf(max_rate, absf(rate))
		max_turn_accel = maxf(max_turn_accel, absf(rate - prev_rate) * 60.0)
		prev_yaw = player.rotation.y
		prev_rate = rate
	_expect(min_speed > player.walk_speed * 0.8, "belok 90°: tetap melangkah (laju terendah %.2f m/s)" % min_speed)
	_expect(rad_to_deg(max_rate) < 220.0, "belok 90°: putaran wajar (maks %.0f°/s)" % rad_to_deg(max_rate))
	_expect(rad_to_deg(max_turn_accel) < 1200.0,
		"belok 90°: putaran mulai/berhenti halus (maks %.0f°/s²)" % rad_to_deg(max_turn_accel))
	player.move_override = local
	await _physics(90)

	player.sprint_override = true
	await _physics(70)
	var s2 := _hspeed(player)
	_expect(absf(s2 - player.run_speed) < 0.15, "Shift: lari kecil (%.2f m/s)" % s2)
	_expect(_anim(player) == &"Run", "animasi Run saat lari (%s)" % _anim(player))
	player.sprint_override = false

	# berbalik 180°: melambat & berputar dulu, tidak pernah bergerak mundur terhadap badan
	player.move_override = -local
	var backward := 0.0
	for i in 90:
		await physics_frame
		var facing := Vector3(sin(player.rotation.y), 0.0, cos(player.rotation.y))
		backward = minf(backward, facing.dot(Vector3(player.linear_velocity.x, 0.0, player.linear_velocity.z)))
	_expect(backward > -0.15, "berbalik tanpa meluncur mundur (min %.2f m/s)" % backward)
	var facing_end := Vector3(sin(player.rotation.y), 0.0, cos(player.rotation.y))
	var want := Vector3(-local.x, 0.0, -local.y).rotated(Vector3.UP, deg_to_rad(player.camera_yaw_deg))
	_expect(facing_end.dot(want.normalized()) > 0.95, "badan sudah menghadap arah baru")

	player.move_override = Vector2.ZERO
	await _physics(2)
	_expect(_hspeed(player) > 0.1, "berhenti tidak seketika (inersia)")
	await _physics(40)
	_expect(_hspeed(player) < 0.01, "berhenti dalam < 0.7 s")
	_expect(_anim(player) == &"Idle", "animasi Idle saat diam (%s)" % _anim(player))

	# kamera: scroll terus mendekat di zoom terdekat -> orang ketiga; terus menjauh -> isometrik
	cam.set_mode(IsoCamera.Mode.ISO)
	for i in 40:
		cam.scroll(-1.0)
	_expect(cam.mode == IsoCamera.Mode.THIRD_PERSON, "scroll mendekat terus: masuk kamera orang ketiga")
	await _frames(5)
	cam.yaw_deg = 100.0
	for i in 40:
		cam.scroll(1.0)
	_expect(cam.mode == IsoCamera.Mode.ISO, "scroll menjauh terus: kembali isometrik")
	await create_timer(0.8).timeout
	_expect(is_equal_approx(fposmod(cam.yaw_deg - 45.0, 90.0), 0.0), "sudut isometrik kembali ke 45°+k·90° (%.1f)" % cam.yaw_deg)
	cam.zoom = 12.0
	await _frames(2)
	_expect(absf(cam.camera.size - 12.0) > 0.5, "zoom meluncur halus, tidak melompat (size %.2f)" % cam.camera.size)
	await create_timer(1.0).timeout
	_expect(absf(cam.camera.size - 12.0) < 0.05, "zoom sampai target (size %.2f)" % cam.camera.size)

	print("MOVE %s (%d gagal)" % ["OK" if _failed == 0 else "FAILED", _failed])
	quit(1 if _failed > 0 else 0)


func _local_dir(player: Player, world_dir: Vector3) -> Vector2:
	var l := world_dir.rotated(Vector3.UP, -deg_to_rad(player.camera_yaw_deg))
	return Vector2(l.x, l.z).normalized()


func _hspeed(p: Player) -> float:
	return Vector2(p.linear_velocity.x, p.linear_velocity.z).length()


func _anim(p: Player) -> StringName:
	var a := p.find_child("AnimationPlayer", true, false) as AnimationPlayer
	return StringName(a.current_animation)


func _expect(ok: bool, msg: String) -> void:
	print("  %s %s" % ["ok  " if ok else "FAIL", msg])
	if not ok:
		_failed += 1


func _frames(n: int) -> void:
	for i in n:
		await process_frame


func _physics(n: int) -> void:
	for i in n:
		await physics_frame
