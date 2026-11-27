extends SceneTree
## Verifikasi kontrol sentuh (headless), menyuntik event sentuh sungguhan:
##   godot --headless --path . -s res://tests/flow_touch.gd -- --touch   (./dev.sh test)

var _failed := 0


func _initialize() -> void:
	Input.set_use_accumulated_input(false)
	change_scene_to_file(SceneRouter.KAMPUNG)
	await _frames(5)
	var player := current_scene.get_node("Player") as Player
	var cam := current_scene.get_node("IsoCamera") as IsoCamera
	var touch := current_scene.get_node("TouchControls") as TouchControls
	var joy := touch.get_node("UI/Joystick") as TouchJoystick
	var lari := touch.get_node("UI/Lari") as TouchButton
	var duduk := touch.get_node("UI/Duduk") as TouchButton
	var kamera := touch.get_node("UI/Kamera") as TouchButton

	_expect(touch.active, "kontrol sentuh aktif (--touch)")
	_expect(joy.size.x > 10.0, "joystick terpasang (%.0f x %.0f px)" % [joy.size.x, joy.size.y])
	print("  layar %s, joystick %s, LARI %s" % [
		root.get_visible_rect().size, joy.get_global_rect(), lari.get_global_rect()])

	# pindah ke lapangan: ruang terbuka
	var layout: Dictionary = current_scene.call("load_layout", "res://data/maps/kampung_sukamaju.json")
	var lap: Dictionary = (layout["buildings"] as Array).filter(
		func(b: Dictionary) -> bool: return b["id"] == "Lapangan")[0]
	player.teleport(Vector3(lap["door"][0], float(lap["door"][1]) + 0.1, lap["door"][2]))
	await _physics(40)

	# --- joystick: sentuh lalu geser ke atas = jalan menjauh dari kamera
	var center := joy.get_global_rect().get_center()
	_down(0, center)
	await _frames(2)
	_expect(joy.touch_index == 0, "joystick menangkap jari")
	_drag(0, center + Vector2(0.0, -joy.radius))
	await _frames(2)
	_expect(joy.value.y < -0.95 and absf(joy.value.x) < 0.05,
		"geser ke atas -> maju (%.2f, %.2f)" % [joy.value.x, joy.value.y])
	_expect(player.move_override == joy.value, "diteruskan ke Player.move_override")
	await _physics(90)
	_expect(absf(_hspeed(player) - player.walk_speed) < 0.15, "pemain jalan (%.2f m/s)" % _hspeed(player))
	_expect(_anim(player) == &"Walk", "animasi Walk (%s)" % _anim(player))

	# --- joystick setengah tekan = jalan lebih lambat
	_drag(0, center + Vector2(0.0, -joy.radius * 0.5))
	await _physics(60)
	var half := _hspeed(player)
	_expect(half > 0.2 and half < player.walk_speed * 0.8, "joystick setengah -> jalan lambat (%.2f m/s)" % half)
	_drag(0, center + Vector2(0.0, -joy.radius))
	await _physics(60)

	# --- tombol LARI (ditahan)
	_down(1, lari.get_global_rect().get_center())
	await _frames(2)
	_expect(lari.pressed and Input.is_action_pressed(&"sprint"), "LARI -> aksi sprint aktif")
	await _physics(120)
	_expect(absf(_hspeed(player) - player.run_speed) < 0.2, "pemain lari (%.2f m/s)" % _hspeed(player))
	_expect(_anim(player) == &"Run", "animasi Run (%s)" % _anim(player))
	_up(1, lari.get_global_rect().get_center())
	await _frames(2)
	_expect(not Input.is_action_pressed(&"sprint"), "LARI dilepas -> sprint mati")

	# --- joystick dilepas: berhenti, kendali kembali ke keyboard
	_up(0, center + Vector2(0.0, -joy.radius))
	await _frames(2)
	_expect(joy.value == Vector2.ZERO and player.move_override == Vector2.ZERO, "joystick dilepas -> berhenti")
	await _physics(90)
	_expect(_hspeed(player) < 0.05, "pemain berhenti (%.2f m/s)" % _hspeed(player))

	# --- tombol DUDUK (sekali tekan -> InputEventAction -> player._unhandled_input)
	_tap(2, duduk)
	await _frames(3)
	_expect(player.is_sitting, "DUDUK -> duduk emok")
	_tap(2, duduk)
	await _frames(3)
	_expect(not player.is_sitting, "DUDUK lagi -> berdiri")

	# --- tombol KAMERA
	_tap(3, kamera)
	await _frames(3)
	_expect(cam.mode == IsoCamera.Mode.THIRD_PERSON, "KAMERA -> kamera orang ketiga")

	# --- geser satu jari di area bebas: putar kamera orang ketiga
	var yaw_tp := cam.yaw_deg
	var p := Vector2(960.0, 300.0)
	_down(4, p)
	for i in 10:
		p += Vector2(20.0, 0.0)
		_drag(4, p)
		await _frames(1)
	_up(4, p)
	_expect(absf(cam.yaw_deg - yaw_tp) > 5.0, "geser layar -> putar kamera (%.0f° -> %.0f°)" % [yaw_tp, cam.yaw_deg])
	_tap(3, kamera)
	await _frames(60)  # tween luncur ke sudut isometrik 0.35 s
	_expect(cam.mode == IsoCamera.Mode.ISO, "KAMERA -> kembali isometrik")
	_expect(is_zero_approx(fposmod(cam.yaw_deg - 45.0, 90.0)),
		"kembali ke sudut isometrik 45° + k·90° (%.0f°)" % cam.yaw_deg)

	# --- dua jari merenggang: zoom mendekat
	var zoom0 := cam.zoom
	var a := Vector2(900.0, 300.0)
	var b := Vector2(1020.0, 300.0)
	_down(5, a)
	_down(6, b)
	for i in 4:  # 120 -> 280 px: ±6 klik zoom, belum sampai batas (tidak ganti mode)
		a += Vector2(-20.0, 0.0)
		b += Vector2(20.0, 0.0)
		_drag(5, a)
		_drag(6, b)
		await _frames(1)
	_up(5, a)
	_up(6, b)
	await _frames(2)
	_expect(cam.zoom < zoom0 - 0.1, "pinch merenggang -> zoom mendekat (%.1f -> %.1f)" % [zoom0, cam.zoom])
	_expect(cam.mode == IsoCamera.Mode.ISO, "pinch kecil tetap isometrik")

	# --- usap satu jari (isometrik): putar sudut 90°
	var yaw0 := cam.yaw_deg
	p = Vector2(960.0, 300.0)
	_down(7, p)
	for i in 12:
		p += Vector2(30.0, 0.0)
		_drag(7, p)
		await _frames(1)
	_up(7, p)
	await _frames(60)  # tween putar 0.35 s
	_expect(absf(wrapf(cam.yaw_deg - (yaw0 - 90.0), -180.0, 180.0)) < 1.0,
		"usap mendatar -> putar 90° (%.0f° -> %.0f°)" % [yaw0, cam.yaw_deg])

	# --- sentuhan di joystick tidak boleh ikut memutar kamera
	var yaw_keep := cam.yaw_deg
	_down(8, center)
	for i in 8:
		_drag(8, center + Vector2(30.0 * i, 0.0))
		await _frames(1)
	_up(8, center)
	await _frames(40)
	_expect(absf(cam.yaw_deg - yaw_keep) < 0.01, "jari di joystick tidak memutar kamera")

	# --- T: sembunyikan / tampilkan kontrol sentuh (uji di PC tanpa argumen --touch)
	var hint := current_scene.find_child("Hint", true, false) as Label
	_key_t()
	await _frames(2)
	_expect(not touch.active and not touch.get_node("UI").visible, "T -> kontrol sentuh disembunyikan")
	_expect(hint.text.begins_with("WASD"), "petunjuk keyboard kembali")
	_down(9, center)
	_drag(9, center + Vector2(0.0, -joy.radius))
	await _frames(2)
	_expect(joy.touch_index == TouchWidget.NO_TOUCH and player.move_override == Vector2.ZERO,
		"joystick tersembunyi tidak menerima sentuhan")
	_up(9, center)
	_key_t()
	await _frames(2)
	_expect(touch.active and touch.get_node("UI").visible, "T lagi -> kontrol sentuh tampil")
	_expect(hint.text.begins_with("Joystick"), "petunjuk sentuh tampil")

	print("TOUCH %s (%d gagal)" % ["OK" if _failed == 0 else "GAGAL", _failed])
	quit(1 if _failed > 0 else 0)


## Koordinat kanvas (1920x1080) -> koordinat jendela, seperti sentuhan asli dari OS.
func _at(canvas_pos: Vector2) -> Vector2:
	return root.get_final_transform() * canvas_pos


func _down(index: int, pos: Vector2) -> void:
	var event := InputEventScreenTouch.new()
	event.index = index
	event.position = _at(pos)
	event.pressed = true
	Input.parse_input_event(event)


func _up(index: int, pos: Vector2) -> void:
	var event := InputEventScreenTouch.new()
	event.index = index
	event.position = _at(pos)
	event.pressed = false
	Input.parse_input_event(event)


func _drag(index: int, pos: Vector2) -> void:
	var event := InputEventScreenDrag.new()
	event.index = index
	event.position = _at(pos)
	event.relative = _at(pos) - _last.get(index, _at(pos))
	_last[index] = _at(pos)
	Input.parse_input_event(event)


func _tap(index: int, button: TouchButton) -> void:
	var pos := button.get_global_rect().get_center()
	_down(index, pos)
	_up(index, pos)


var _last: Dictionary = {}


func _key_t() -> void:
	var event := InputEventKey.new()
	event.physical_keycode = KEY_T
	event.pressed = true
	Input.parse_input_event(event)
	event = event.duplicate()
	event.pressed = false
	Input.parse_input_event(event)


func _hspeed(player: Player) -> float:
	return Vector3(player.linear_velocity.x, 0.0, player.linear_velocity.z).length()


func _anim(player: Player) -> StringName:
	var ap := player.find_child("AnimationPlayer", true, false) as AnimationPlayer
	return ap.current_animation if ap else &""


func _frames(n: int) -> void:
	for i in n:
		await process_frame


func _physics(n: int) -> void:
	for i in n:
		await physics_frame


func _expect(ok: bool, msg: String) -> void:
	if not ok:
		_failed += 1
	print("  %s %s" % ["ok  " if ok else "GAGAL", msg])
