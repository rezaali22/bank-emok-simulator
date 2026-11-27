class_name TouchControls
extends CanvasLayer
## Kontrol sentuh untuk HP (Android): joystick kiri untuk jalan, tombol kanan untuk
## lari / aksi / duduk / ganti kamera, sisa layar untuk kamera:
##   - geser satu jari : putar kamera (mode orang ketiga) atau usap untuk putar 90° (isometrik)
##   - dua jari        : zoom (mendekat terus di zoom terdekat = masuk kamera belakang, sama
##                       seperti scroll di PC)
##
## Tidak terikat scene tertentu: pemain dicari lewat grup "player", kamera lewat grup "iso_camera",
## jadi scene cukup meng-instance `scenes/ui/TouchControls.tscn`.
##
## Tombol memakai aksi InputMap yang sama dengan keyboard (lihat TouchButton), joystick mengisi
## `Player.move_override`. Jadi kontrol keyboard tetap jalan berbarengan.
##
## Tampil otomatis di perangkat mobile, atau begitu layar disentuh (laptop layar sentuh).
## Di PC: tekan T (aksi "touch_toggle") untuk menampilkan/menyembunyikan — mouse jadi pengganti
## jari. Atau jalankan dengan `./dev.sh run -- --touch`.

enum Visibility {
	AUTO,    ## tampil di perangkat mobile, atau bila dijalankan dengan argumen --touch
	ALWAYS,  ## selalu tampil (mis. PC dengan layar sentuh)
	NEVER,
}

@export var visibility_mode: Visibility = Visibility.AUTO
## Teks petunjuk yang menggantikan isi label "Hint" di HUD scene saat kontrol sentuh aktif.
@export_multiline var hint_text: String = "Joystick: jalan · LARI · AKSI: interaksi · DUDUK · KAMERA: ganti sudut · geser layar: putar · dua jari: zoom"
@export_group("Gerakan kamera")
## Jarak usapan (piksel) untuk memutar sudut isometrik 90°.
@export var swipe_rotate_px: float = 150.0
## Perubahan jarak dua jari untuk satu "klik" zoom (samakan dengan IsoCamera.zoom_step).
@export var pinch_notch: float = 1.15
## Pengali kepekaan putar kamera orang ketiga saat digeser dengan jari.
@export var orbit_sensitivity: float = 1.6

## Pilihan pemain lewat T / sentuhan pertama, bertahan antar scene: -1 = belum (pakai AUTO), 0 / 1.
static var _choice: int = -1

## True bila kontrol sentuh dipakai (perangkat mobile / dipaksa --touch / dinyalakan T).
var active: bool = false
var _keyboard_hint: String = ""
var _hint: Label
var _player: Player
var _camera: IsoCamera
var _feeding: bool = false
## Jari yang tidak dipakai joystick/tombol (sisa layar = kendali kamera): indeks -> posisi.
var _touches: Dictionary[int, Vector2] = {}
var _pinch_dist: float = 0.0
var _pinch_accum: float = 0.0
var _swipe: float = 0.0

@onready var _ui: Control = $UI
@onready var _joystick: TouchJoystick = $UI/Joystick


func _ready() -> void:
	_find_hint()
	_apply_safe_area()
	get_viewport().size_changed.connect(_apply_safe_area)
	set_active(_should_show())


## Tampilkan / sembunyikan kontrol sentuh. Saat mati, joystick & tombol tidak menerima input sama sekali.
func set_active(on: bool) -> void:
	active = on
	_ui.visible = on
	_ui.process_mode = Node.PROCESS_MODE_INHERIT if on else Node.PROCESS_MODE_DISABLED
	set_process(on)
	TouchWidget.mouse_as_touch = on and not _is_touch_device()  # di PC: mouse jadi pengganti jari
	_touches.clear()
	if not on and _feeding:
		var player := _get_player()
		if player != null:
			player.move_override = Vector2.ZERO
		_feeding = false
	if _hint != null and hint_text != "":
		_hint.text = hint_text if on else _keyboard_hint


func _input(event: InputEvent) -> void:
	if event.is_action_pressed(&"touch_toggle") and visibility_mode != Visibility.NEVER:
		_choice = 0 if active else 1
		set_active(not active)
		get_viewport().set_input_as_handled()
		return
	var touch := event as InputEventScreenTouch
	# layar benar-benar disentuh & pemain belum memilih lewat T: munculkan kontrol
	# (sentuhan berikutnya langsung dipakai)
	if not active and touch != null and touch.pressed and _choice == -1 and visibility_mode == Visibility.AUTO:
		_choice = 1
		set_active(true)


## Jauhkan joystick & tombol dari poni / lubang kamera / bilah navigasi HP (safe area OS).
func _apply_safe_area() -> void:
	if not OS.has_feature("mobile"):
		return  # di PC safe area = seluruh monitor, bukan jendela game
	var window := Vector2(DisplayServer.window_get_size())
	var safe := Rect2(DisplayServer.get_display_safe_area())
	if safe.size.x <= 0.0 or safe.size.y <= 0.0:
		return
	var to_canvas := get_viewport().get_final_transform().affine_inverse()
	var top_left := to_canvas * safe.position
	var bottom_right := to_canvas * safe.end
	var full := to_canvas * window
	_ui.offset_left = maxf(top_left.x, 0.0)
	_ui.offset_top = maxf(top_left.y, 0.0)
	_ui.offset_right = minf(bottom_right.x - full.x, 0.0)
	_ui.offset_bottom = minf(bottom_right.y - full.y, 0.0)


func _should_show() -> bool:
	match visibility_mode:
		Visibility.ALWAYS:
			return true
		Visibility.NEVER:
			return false
	if _choice != -1:
		return _choice == 1
	return _is_touch_device() or _forced()


func _is_touch_device() -> bool:
	return OS.has_feature("mobile") and DisplayServer.is_touchscreen_available()


func _forced() -> bool:
	return OS.get_cmdline_args().has("--touch") or OS.get_cmdline_user_args().has("--touch")


## Label petunjuk keyboard di HUD scene (bernama "Hint"): diganti petunjuk sentuh selama aktif.
func _find_hint() -> void:
	var scene: Node = owner if owner != null else get_parent()
	_hint = scene.find_child("Hint", true, false) as Label if scene != null else null
	if _hint != null:
		_keyboard_hint = _hint.text


func _process(_delta: float) -> void:
	var player := _get_player()
	if player == null:
		return
	# hanya menulis saat joystick dipakai: tanpa sentuhan, keyboard & move_override lain tetap jalan
	if _joystick.pressed:
		player.move_override = _joystick.value
		_feeding = true
	elif _feeding:
		player.move_override = Vector2.ZERO
		_feeding = false


## Sentuhan yang tidak diambil joystick/tombol (sudah ditandai handled) = kendali kamera.
func _unhandled_input(event: InputEvent) -> void:
	if not active:
		return
	var touch := event as InputEventScreenTouch
	if touch != null:
		if touch.pressed:
			_touches[touch.index] = touch.position
		else:
			_touches.erase(touch.index)
		_reset_gesture()
		return
	var drag := event as InputEventScreenDrag
	if drag != null:
		if not _touches.has(drag.index):
			return  # jari ini milik joystick/tombol
		_touches[drag.index] = drag.position
		if _touches.size() >= 2:
			_pinch()
		else:
			_drag_camera(drag.relative)
		return
	if not TouchWidget.mouse_as_touch or event.device == InputEvent.DEVICE_ID_EMULATION:
		return  # mouse tiruan dari jari: geraknya sudah dihitung lewat ScreenDrag di atas
	var motion := event as InputEventMouseMotion
	if motion != null and motion.button_mask & MOUSE_BUTTON_MASK_LEFT:
		_drag_camera(motion.relative)


func _reset_gesture() -> void:
	_pinch_dist = _finger_distance()
	_pinch_accum = 0.0
	_swipe = 0.0


func _finger_distance() -> float:
	if _touches.size() < 2:
		return 0.0
	var points: Array = _touches.values()
	var a: Vector2 = points[0]
	var b: Vector2 = points[1]
	return a.distance_to(b)


## Dua jari merenggang/merapat = zoom. Dihitung dalam satuan "klik scroll" supaya memakai
## logika zoom yang sama dengan PC (termasuk ganti mode kamera di batas zoom).
func _pinch() -> void:
	var dist := _finger_distance()
	var camera := _get_camera()
	if camera == null or dist <= 0.0 or _pinch_dist <= 0.0:
		_pinch_dist = dist
		return
	_pinch_accum += log(_pinch_dist / dist) / log(maxf(pinch_notch, 1.01))
	_pinch_dist = dist
	while absf(_pinch_accum) >= 1.0:
		var step := signf(_pinch_accum)
		_pinch_accum -= step
		camera.scroll(step)


func _drag_camera(relative: Vector2) -> void:
	var camera := _get_camera()
	if camera == null:
		return
	if camera.mode == IsoCamera.Mode.THIRD_PERSON:
		camera.orbit(relative * orbit_sensitivity)
		return
	_swipe += relative.x  # isometrik: usap mendatar = putar 90° (searah dengan putar di PC)
	if absf(_swipe) >= swipe_rotate_px:
		camera.rotate_view(-1 if _swipe > 0.0 else 1)
		_swipe = 0.0


func _get_player() -> Player:
	if _player == null or not is_instance_valid(_player):
		_player = get_tree().get_first_node_in_group(&"player") as Player
	return _player


func _get_camera() -> IsoCamera:
	if _camera == null or not is_instance_valid(_camera):
		_camera = get_tree().get_first_node_in_group(&"iso_camera") as IsoCamera
	return _camera
