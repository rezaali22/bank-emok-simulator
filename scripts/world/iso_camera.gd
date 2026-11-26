class_name IsoCamera
extends Node3D
## Kamera game dengan dua mode:
##   ISO          - isometrik ortografis (pitch 35, yaw 45), sama dengan preview Blender
##   THIRD_PERSON - perspektif di belakang pemain, putar dengan klik kanan + geser mouse
## Toggle: aksi "camera_toggle" (V). Q/E putar 90°. Scroll: zoom / jarak.
## Juga mengatur bayangan matahari agar resolusinya fokus di area yang terlihat.

enum Mode { ISO, THIRD_PERSON }

@export var target_path: NodePath
@export var sun_path: NodePath
@export var mode: Mode = Mode.ISO
@export var follow_speed: float = 8.0
@export var yaw_deg: float = 45.0

@export_group("Isometrik")
@export var pitch_deg: float = 35.0
@export var distance: float = 45.0  # cukup jauh agar bukit latar tak terpotong near plane (zoom 45); lebih jauh = presisi bayangan turun
@export_range(3.0, 60.0) var zoom: float = 9.0
@export var zoom_min: float = 4.0
@export var zoom_max: float = 18.0
@export var zoom_step: float = 1.0

@export_group("Orang ketiga")
@export var tp_pitch_deg: float = 14.0
@export var tp_distance: float = 4.2
@export var tp_distance_min: float = 1.6
@export var tp_distance_max: float = 9.0
@export var tp_height: float = 1.45
@export var tp_fov: float = 55.0
@export var mouse_sensitivity: float = 0.25

## Warna latar mode isometrik (pengganti langit).
@export var iso_background: Color = Color(0.68, 0.78, 0.86)

var _target: Node3D
var _sun: DirectionalLight3D
var _iso_env: Environment
var _iso_env_source: Environment
var _yaw_tween: Tween
var _dragging: bool = false

@onready var camera: Camera3D = $Camera3D


func _ready() -> void:
	add_to_group(&"iso_camera")
	_target = get_node_or_null(target_path) as Node3D
	_sun = get_node_or_null(sun_path) as DirectionalLight3D
	_apply()
	snap()


## Pindahkan kamera langsung ke target (tanpa lerp), mis. setelah spawn.
func snap() -> void:
	if _target:
		global_position = _focus_point()
	if mode == Mode.THIRD_PERSON:
		_update_third_person_collision(1.0)


func set_mode(m: Mode) -> void:
	mode = m
	_apply()
	snap()


func _focus_point() -> Vector3:
	var up := tp_height if mode == Mode.THIRD_PERSON else 0.0
	return _target.global_position + Vector3.UP * up


func _apply() -> void:
	if camera == null:  # dipanggil sebelum _ready: diterapkan nanti di _ready
		return
	if mode == Mode.ISO:
		camera.projection = Camera3D.PROJECTION_ORTHOGONAL
		camera.size = zoom
		camera.rotation_degrees = Vector3(-pitch_deg, yaw_deg, 0.0)
		camera.position = camera.basis.z * distance + Vector3(0.0, 0.6, 0.0)
		camera.far = 400.0
	else:
		camera.projection = Camera3D.PROJECTION_PERSPECTIVE
		camera.fov = tp_fov
		camera.rotation_degrees = Vector3(-tp_pitch_deg, yaw_deg, 0.0)
		camera.position = camera.basis.z * tp_distance
		camera.far = 400.0
	var player := _target as Player
	if player:
		player.camera_yaw_deg = yaw_deg
	_configure_shadows()
	_configure_background()


## Dipanggil DayLighting saat preset grafis berubah (salinan environment isometrik dibuat ulang).
func refresh_environment() -> void:
	_iso_env = null
	_configure_background()


## Kamera ortografis tidak cocok menampilkan langit (muncul coretan awan): pakai warna kabut polos.
## Ambient & pantulan tetap dari langit (environment dunia).
func _configure_background() -> void:
	if mode == Mode.THIRD_PERSON:
		camera.environment = null
		return
	var world_env := get_world_3d().environment if is_inside_tree() else null
	if world_env == null:
		return
	if _iso_env == null or _iso_env_source != world_env:
		_iso_env_source = world_env
		_iso_env = world_env.duplicate() as Environment
		_iso_env.background_mode = Environment.BG_COLOR
		_iso_env.background_color = iso_background
		# kamera ortografis selalu ±20 m dari objek: kabut hanya menutup seluruh layar secara rata
		_iso_env.fog_enabled = false
		_iso_env.adjustment_saturation = world_env.adjustment_saturation * 1.06
	camera.environment = _iso_env


func _configure_shadows() -> void:
	if _sun == null:
		return
	if mode == Mode.ISO:
		# Kamera ortografis berjarak `distance` dari objek, jadi kedalaman 0..(distance - zoom) kosong.
		# PSSM 2 split: split 1 menutup ruang kosong itu, split 2 (resolusi penuh) menutup area terlihat.
		# Catatan: SHADOW_ORTHOGONAL tidak menghasilkan bayangan sama sekali dengan kamera ortografis (Godot 4.7).
		var max_d := distance + zoom * 1.6
		_sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
		_sun.directional_shadow_max_distance = max_d
		_sun.directional_shadow_split_1 = clampf((distance - zoom * 0.9) / max_d, 0.05, 0.95)
		_sun.directional_shadow_blend_splits = false
		# area terlihat ada di ujung max_distance; fade bawaan (0.8) akan membuatnya pudar berbintik
		_sun.directional_shadow_fade_start = 1.0
	else:
		_sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
		_sun.directional_shadow_fade_start = 0.8
		_sun.directional_shadow_max_distance = 60.0


func _process(delta: float) -> void:
	if _target == null:
		return
	global_position = global_position.lerp(_focus_point(), clampf(follow_speed * delta, 0.0, 1.0))
	if mode == Mode.THIRD_PERSON:
		_update_third_person_collision(clampf(10.0 * delta, 0.0, 1.0))


## Majukan kamera jika terhalang dinding/bangunan (layer world).
func _update_third_person_collision(blend: float) -> void:
	var dir := camera.basis.z
	var from := global_position
	var query := PhysicsRayQueryParameters3D.create(from, from + dir * tp_distance, 1)
	if _target is CollisionObject3D:
		query.exclude = [(_target as CollisionObject3D).get_rid()]
	var hit := get_world_3d().direct_space_state.intersect_ray(query)
	var d := tp_distance
	if not hit.is_empty():
		d = maxf(from.distance_to(hit["position"]) - 0.25, 0.5)
	var current := camera.position.length()
	camera.position = dir * (d if d < current else lerpf(current, d, blend))


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed(&"camera_toggle"):
		set_mode(Mode.THIRD_PERSON if mode == Mode.ISO else Mode.ISO)
		return
	var mb := event as InputEventMouseButton
	if mb:
		if mb.button_index == MOUSE_BUTTON_RIGHT:
			_dragging = mb.pressed
		elif mb.pressed and mb.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
			var s := -1.0 if mb.button_index == MOUSE_BUTTON_WHEEL_UP else 1.0
			if mode == Mode.ISO:
				zoom = clampf(zoom + s * zoom_step, zoom_min, zoom_max)
			else:
				tp_distance = clampf(tp_distance + s * 0.5, tp_distance_min, tp_distance_max)
			_apply()
	var mm := event as InputEventMouseMotion
	if mm and _dragging and mode == Mode.THIRD_PERSON:
		yaw_deg -= mm.relative.x * mouse_sensitivity
		tp_pitch_deg = clampf(tp_pitch_deg + mm.relative.y * mouse_sensitivity, -10.0, 60.0)
		_apply()
	if event.is_action_pressed(&"camera_rotate_left"):
		_rotate(-90.0)
	elif event.is_action_pressed(&"camera_rotate_right"):
		_rotate(90.0)


func _rotate(amount: float) -> void:
	if _yaw_tween and _yaw_tween.is_running():
		return
	_yaw_tween = create_tween().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	_yaw_tween.tween_method(func(v: float) -> void:
		yaw_deg = v
		_apply(), yaw_deg, yaw_deg + amount, 0.35)
