class_name TouchButton
extends TouchWidget
## Tombol bundar layar sentuh yang mengirim aksi InputMap, jadi kode yang sudah ada
## (interact di kampung.gd, sit_toggle di player.gd, camera_toggle di iso_camera.gd)
## bereaksi sama seperti saat tombol keyboard ditekan.
##
##   hold = false : sekali tekan -> InputEventAction tekan lalu lepas, dibaca handler
##                  _unhandled_input lewat event.is_action_pressed()
##   hold = true  : aksi aktif selama jari menempel (mis. lari, yang dibaca dengan
##                  Input.is_action_pressed())

signal state_changed(is_pressed: bool)

@export var text: String = ""
@export var action: StringName = &""
## Aksi ditahan selama jari menempel (bukan sekali tekan).
@export var hold: bool = false
@export var font_size: int = 24
## Pelebaran area sentuh dari lingkaran yang digambar (1.0 = tepat, lebih besar = lebih mudah kena).
@export var touch_scale: float = 1.15

@export_group("Warna")
@export var fill_color: Color = Color(0, 0, 0, 0.28)
@export var fill_color_pressed: Color = Color(1, 1, 1, 0.36)
@export var ring_color: Color = Color(1, 1, 1, 0.45)
@export var text_color: Color = Color(1, 1, 1, 0.95)

var pressed: bool = false


func _touch_down(local: Vector2) -> bool:
	if (size * 0.5).distance_to(local) > _radius() * touch_scale:
		return false
	_set_pressed(true)
	return true


func _touch_up() -> void:
	_set_pressed(false)


func _radius() -> float:
	return minf(size.x, size.y) * 0.5


func _set_pressed(is_down: bool) -> void:
	if pressed == is_down:
		return
	pressed = is_down
	queue_redraw()
	_send_action(is_down)
	state_changed.emit(is_down)


func _send_action(is_down: bool) -> void:
	if action == &"" or not InputMap.has_action(action):
		return
	if hold:
		if is_down:
			Input.action_press(action)
		else:
			Input.action_release(action)
	elif is_down:
		Input.parse_input_event(_action_event(true))
		Input.parse_input_event(_action_event(false))


func _action_event(is_down: bool) -> InputEventAction:
	var event := InputEventAction.new()
	event.action = action
	event.pressed = is_down
	event.strength = 1.0 if is_down else 0.0
	return event


func _draw() -> void:
	var center := size * 0.5
	var r := _radius()
	draw_circle(center, r, fill_color_pressed if pressed else fill_color)
	draw_arc(center, r - 1.5, 0.0, TAU, 64, ring_color, 3.0, true)
	if text == "":
		return
	var font := get_theme_default_font()
	var pos := Vector2(0.0, center.y + font.get_height(font_size) * 0.3)
	draw_string_outline(font, pos, text, HORIZONTAL_ALIGNMENT_CENTER, size.x, font_size, 5, Color(0, 0, 0, 0.7))
	draw_string(font, pos, text, HORIZONTAL_ALIGNMENT_CENTER, size.x, font_size, text_color)
