class_name TouchJoystick
extends TouchWidget
## Joystick analog layar sentuh (satu jari) untuk jalan.
##
## Jari boleh menyentuh di mana saja dalam area kontrol: pangkal joystick pindah ke titik sentuh
## (tetap di dalam area) lalu knob mengikuti jari sampai sejauh `radius` — jadi ibu jari tidak
## perlu tepat mengenai lingkaran. Dilepas = pangkal kembali ke tengah.
##
## `value` dibaca TouchControls tiap frame dan diteruskan ke `Player.move_override`, searah layar:
## x = kanan (+) / kiri (-), y = bawah (+) / atas (-) — sama dengan `Input.get_vector` keyboard.

## Jarak maksimum knob dari pangkal (piksel, acuan layar 1920x1080).
@export var radius: float = 100.0
@export var knob_radius: float = 44.0
## Bagian awal gerakan yang diabaikan (0..1): sentuhan nyaris diam tidak membuat pemain merayap.
## Di atas deadzone nilainya diskala ulang 0..1 supaya langkah lambat tetap bisa.
@export_range(0.0, 0.5, 0.01) var deadzone: float = 0.1

@export_group("Warna")
@export var base_color: Color = Color(0, 0, 0, 0.18)
@export var ring_color: Color = Color(1, 1, 1, 0.35)
@export var knob_color: Color = Color(1, 1, 1, 0.28)
@export var knob_color_active: Color = Color(1, 1, 1, 0.5)

## Arah gerak analog (ZERO = tidak disentuh, pemain memakai keyboard).
var value: Vector2 = Vector2.ZERO
var pressed: bool = false

var _center: Vector2
var _knob: Vector2


func _ready() -> void:
	super()
	_reset()
	resized.connect(_reset)


func _reset() -> void:
	_center = size * 0.5
	_knob = _center
	value = Vector2.ZERO
	pressed = false
	queue_redraw()


func _touch_down(local: Vector2) -> bool:
	if not Rect2(Vector2.ZERO, size).has_point(local):
		return false
	_center = _inside(local)  # pangkal pindah ke jari
	_knob = local
	_update()
	return true


func _touch_move(local: Vector2) -> void:
	_knob = local
	_update()


func _touch_up() -> void:
	_reset()


## Pangkal joystick dijaga agar lingkarannya tidak keluar dari area kontrol.
func _inside(local: Vector2) -> Vector2:
	var margin := radius + knob_radius * 0.5
	return Vector2(
		clampf(local.x, margin, maxf(size.x - margin, margin)),
		clampf(local.y, margin, maxf(size.y - margin, margin)))


func _update() -> void:
	var offset := (_knob - _center).limit_length(radius)
	var amount := offset.length() / maxf(radius, 0.001)
	value = Vector2.ZERO if amount <= deadzone else offset.normalized() * inverse_lerp(deadzone, 1.0, amount)
	pressed = true
	queue_redraw()


func _draw() -> void:
	var knob := _center + (_knob - _center).limit_length(radius)
	draw_circle(_center, radius + knob_radius * 0.5, base_color)
	draw_arc(_center, radius, 0.0, TAU, 72, ring_color, 3.0, true)
	draw_circle(knob, knob_radius, knob_color_active if pressed else knob_color)
	draw_arc(knob, knob_radius, 0.0, TAU, 48, ring_color, 2.0, true)
