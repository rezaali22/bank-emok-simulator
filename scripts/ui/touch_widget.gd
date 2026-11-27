class_name TouchWidget
extends Control
## Dasar kontrol layar sentuh (joystick & tombol): menangkap satu jari dari event sentuh
## — atau klik kiri mouse saat kontrol sentuh diuji di PC — lalu meneruskannya ke turunan
## sebagai posisi lokal widget (`_touch_down` / `_touch_move` / `_touch_up`).
##
## Event yang diterima widget ditandai handled, jadi jari yang memegang joystick/tombol tidak
## ikut memutar atau men-zoom kamera (lihat TouchControls yang memakai _unhandled_input).

const NO_TOUCH := -1
## Indeks "jari" semu untuk klik mouse (tidak akan bentrok dengan indeks jari asli).
const MOUSE_TOUCH := 1000

## True bila mouse dipakai sebagai pengganti jari (uji coba kontrol sentuh di PC).
## Diatur TouchControls; di HP selalu false supaya tidak dobel dengan mouse tiruan
## bawaan Android (emulate_mouse_from_touch).
static var mouse_as_touch: bool = false

## Indeks jari yang sedang memegang widget ini (NO_TOUCH = tidak dipegang).
var touch_index: int = NO_TOUCH


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE  # input ditangani _input + uji titik sendiri
	focus_mode = Control.FOCUS_NONE             # jangan menelan InputEventAction tombol sentuh


func _input(event: InputEvent) -> void:
	var touch := event as InputEventScreenTouch
	if touch != null:
		_route_press(touch.index, touch.position, touch.pressed)
		return
	var drag := event as InputEventScreenDrag
	if drag != null:
		_route_move(drag.index, drag.position)
		return
	# Mouse tiruan dari sentuhan (emulate_mouse_from_touch, device = EMULATION) dikirim Godot
	# SEBELUM event sentuhnya: harus diabaikan, kalau tidak satu jari diproses dua kali.
	if not mouse_as_touch or event.device == InputEvent.DEVICE_ID_EMULATION:
		return
	var button := event as InputEventMouseButton
	if button != null and button.button_index == MOUSE_BUTTON_LEFT:
		_route_press(MOUSE_TOUCH, button.position, button.pressed)
		return
	var motion := event as InputEventMouseMotion
	if motion != null and motion.button_mask & MOUSE_BUTTON_MASK_LEFT:
		_route_move(MOUSE_TOUCH, motion.position)


func _route_press(index: int, pos: Vector2, is_down: bool) -> void:
	if is_down:
		if touch_index != NO_TOUCH or not _touch_down(to_widget(pos)):
			return
		touch_index = index
	elif index == touch_index:
		touch_index = NO_TOUCH
		_touch_up()
	else:
		return
	get_viewport().set_input_as_handled()


func _route_move(index: int, pos: Vector2) -> void:
	if index != touch_index:
		return
	_touch_move(to_widget(pos))
	get_viewport().set_input_as_handled()


## Posisi event (koordinat layar) -> koordinat lokal widget.
func to_widget(pos: Vector2) -> Vector2:
	return get_global_transform_with_canvas().affine_inverse() * pos


## Jari mulai menyentuh. Kembalikan true bila widget menerimanya (mis. titik di dalam areanya);
## false = event dibiarkan lewat (mis. jadi putar kamera).
func _touch_down(_local: Vector2) -> bool:
	return false


func _touch_move(_local: Vector2) -> void:
	pass


func _touch_up() -> void:
	pass
