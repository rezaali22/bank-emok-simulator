class_name Player
extends CharacterBody3D
## Kontrol player sementara (prototipe M2): jalan WASD relatif kamera isometrik,
## animasi Idle / Walk / Sit_Emok dari woman.glb.

const ANIM_IDLE := &"Idle"
const ANIM_WALK := &"Walk"
const ANIM_SIT := &"Sit_Emok"
## Kecepatan langkah asli animasi Walk (m/s) agar kaki tidak "meluncur".
const WALK_ANIM_SPEED := 0.95

@export var walk_speed: float = 1.5
@export var turn_speed: float = 12.0
## Yaw kamera (derajat). Diatur oleh IsoCamera saat kamera diputar.
@export var camera_yaw_deg: float = 45.0

## Tinggi undakan maksimum yang bisa dinaiki otomatis (teras 0.26 m, anak tangga masjid 0.22 m).
@export var step_height: float = 0.35

var is_sitting: bool = false
## Input gerak buatan (test otomatis, nanti klik-untuk-jalan / cutscene). ZERO = pakai keyboard.
var move_override: Vector2 = Vector2.ZERO
var _anim: AnimationPlayer
## Titik kembali jika jatuh dari peta. Diatur ulang oleh scene saat spawn.
var respawn_position: Vector3

@onready var _model: Node3D = $Model


func _ready() -> void:
	respawn_position = global_position
	floor_snap_length = step_height + 0.05  # tetap menempel saat turun undakan
	_setup_skin(_model)
	_anim = _model.find_child("AnimationPlayer", true, false) as AnimationPlayer
	if _anim == null:
		push_error("Player: AnimationPlayer tidak ditemukan di model")
		return
	for anim_name: StringName in [ANIM_IDLE, ANIM_WALK, ANIM_SIT]:
		if _anim.has_animation(anim_name):
			_anim.get_animation(anim_name).loop_mode = Animation.LOOP_LINEAR
	_anim.play(ANIM_IDLE)


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed(&"sit_toggle") and is_on_floor():
		is_sitting = not is_sitting


func _physics_process(delta: float) -> void:
	var input: Vector2 = Input.get_vector(&"move_left", &"move_right", &"move_forward", &"move_back")
	if move_override != Vector2.ZERO:
		input = move_override
	if input != Vector2.ZERO:
		is_sitting = false

	var dir: Vector3 = Vector3(input.x, 0.0, input.y).rotated(Vector3.UP, deg_to_rad(camera_yaw_deg))
	velocity.x = dir.x * walk_speed
	velocity.z = dir.z * walk_speed
	if not is_on_floor():
		velocity += get_gravity() * delta
	var was_on_floor := is_on_floor()
	var h_motion := Vector3(velocity.x, 0.0, velocity.z) * delta
	move_and_slide()
	if was_on_floor and is_on_wall() and h_motion.length_squared() > 0.0:
		_try_step_up(h_motion)

	if dir.length_squared() > 0.0001:
		# depan model = +Z
		var target_yaw: float = atan2(dir.x, dir.z)
		rotation.y = lerp_angle(rotation.y, target_yaw, clampf(turn_speed * delta, 0.0, 1.0))

	if global_position.y < -5.0:
		global_position = respawn_position
		velocity = Vector3.ZERO

	_update_animation(dir.length())


## Naik undakan: uji gerak naik → maju → turun. Berhasil jika mendarat di permukaan datar yang lebih tinggi.
func _try_step_up(motion: Vector3) -> void:
	motion = motion.normalized() * maxf(motion.length(), 0.08)
	var params := PhysicsTestMotionParameters3D.new()
	var result := PhysicsTestMotionResult3D.new()
	var t := global_transform
	params.from = t
	params.motion = Vector3.UP * step_height
	if PhysicsServer3D.body_test_motion(get_rid(), params, result):
		return  # terhalang di atas
	t.origin += Vector3.UP * step_height
	params.from = t
	params.motion = motion
	if PhysicsServer3D.body_test_motion(get_rid(), params, result):
		return  # masih terhalang: dinding, bukan undakan
	t.origin += motion
	params.from = t
	params.motion = Vector3.DOWN * (step_height + 0.05)
	if not PhysicsServer3D.body_test_motion(get_rid(), params, result):
		return  # tidak ada pijakan
	if result.get_collision_normal().y < 0.7:
		return  # pijakan terlalu miring
	var landing := t.origin + result.get_travel()
	if landing.y - global_position.y > 0.01:
		global_position = landing


func _update_animation(move_amount: float) -> void:
	if _anim == null:
		return
	var target: StringName = ANIM_IDLE
	var speed_scale: float = 1.0
	if is_sitting:
		target = ANIM_SIT
	elif move_amount > 0.01:
		target = ANIM_WALK
		speed_scale = walk_speed * move_amount / WALK_ANIM_SPEED
	if _anim.current_animation != target:
		_anim.play(target, 0.2)
	_anim.speed_scale = speed_scale


## Kulit realistis: subsurface scattering (cahaya tembus kulit) pada material M_Kulit dari glb.
func _setup_skin(root: Node) -> void:
	for node in root.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		for i in mi.mesh.get_surface_count():
			var mat := mi.mesh.surface_get_material(i) as StandardMaterial3D
			if mat and mat.resource_name == "M_Kulit":
				var skin := mat.duplicate() as StandardMaterial3D
				skin.subsurf_scatter_enabled = true
				skin.subsurf_scatter_strength = 0.35
				skin.subsurf_scatter_skin_mode = true
				mi.set_surface_override_material(i, skin)
