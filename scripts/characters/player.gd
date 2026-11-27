class_name Player
extends RigidBody3D
## Kontrol pemain berbasis fisika (RigidBody3D): WASD relatif kamera, Shift = lari kecil.
##
## Badan = silinder kaku bermassa (bukan kinematik). Pola "kapsul melayang" (umum di game berbasis fisika):
##   - silinder mulai ±0.36 m di atas kaki; ray ke bawah mengukur jarak tanah dan gaya pegas-peredam
##     menahan badan setinggi berdiri. Undakan <= step_height (teras 0.26 m, tangga masjid 0.22 m)
##     terlewati alami, turun undakan tetap menempel, mendarat diredam.
##   - jalan/rem = impuls traksi dari kaki ke tanah, dibatasi percepatan (m/s²): momentum nyata,
##     tertahan dinding, bisa terdorong & mendorong benda fisik lain.
##   - rotasi X/Z dikunci (tidak terguling). Belok: arah WASD dihaluskan, kecepatan putar dibatasi
##     percepatan samping (busur melebar saat laju tinggi) & percepatan sudut (mulai/berhenti halus);
##     langkah hanya melambat untuk belok tajam, berbalik = berputar di tempat. Gerak menyamping sisa
##     momentum diredam cengkeram kaki, jadi lintasan melengkung, tidak patah.
##   - model condong ke dalam belokan & saat mempercepat/mengerem; animasi Idle/Walk/Run dari laju nyata,
##     tempo animasi = laju (kaki tidak meluncur).

const ANIM_IDLE := &"Idle"
const ANIM_WALK := &"Walk"
const ANIM_RUN := &"Run"
const ANIM_SIT := &"Sit_Emok"
## Kecepatan langkah asli animasi (m/s, dicetak build_character_human.py) agar kaki tidak meluncur.
const WALK_ANIM_SPEED := 0.98
const RUN_ANIM_SPEED := 2.66

@export var walk_speed: float = 1.4
@export var run_speed: float = 3.0
## m/s²: traksi saat mempercepat / mengerem (dibatasi gesekan kaki).
@export var acceleration: float = 4.5
@export var deceleration: float = 7.0
## Porsi traksi saat melayang (jatuh / melompat turun).
@export var air_control: float = 0.1
@export_group("Belok")
## Waktu (detik) arah input keyboard berpindah ke arah baru: WASD digital -> arah analog yang mulus.
@export var input_smoothing_time: float = 0.12
## Kecepatan putar badan maksimum (derajat/detik) saat diam / berputar di tempat.
@export var turn_rate_deg: float = 300.0
## m/s²: percepatan samping maksimum saat belok. Kecepatan putar <= ini / laju, jadi makin cepat
## bergerak makin lebar busur beloknya (jalan ±160°/s, lari ±75°/s).
@export var lateral_accel: float = 4.0
## Percepatan sudut maksimum (derajat/s²): putaran mulai & berhenti halus, tidak patah.
@export var turn_accel_deg: float = 900.0
## Penguatan arah: kecepatan putar yang diminta per radian selisih arah (makin kecil makin lembut).
@export var turn_gain: float = 4.0
## Selisih arah (derajat) mulai & hampir penuh memperlambat langkah: di bawah awal tetap melaju
## sambil membusur, di atas akhir berputar di tempat.
@export var slow_turn_start_deg: float = 50.0
@export var slow_turn_full_deg: float = 160.0
## m/s²: cengkeram kaki meredam gerak menyamping (sisa momentum saat badan sudah berbelok).
@export var lateral_grip: float = 9.0
@export_group("")
## Condong model: derajat per (rad/s x m/s) saat belok, derajat per m/s² saat mempercepat/mengerem.
@export var lean_turn: float = 2.2
@export var lean_accel: float = 1.2
@export var lean_max_deg: float = 7.0
## Yaw kamera (derajat). Diatur oleh IsoCamera saat kamera diputar.
@export var camera_yaw_deg: float = 45.0

@export_group("Pegas kaki")
## Undakan maksimum yang dilangkahi (= jarak kaki ke dasar silinder badan).
@export var step_height: float = 0.35
## Frekuensi (Hz) & rasio redaman pegas penahan badan.
@export var spring_hz: float = 2.5
@export var spring_damping: float = 0.9
## Seberapa jauh di bawah kaki tanah masih "dipegang" (turun undakan tanpa melayang).
@export var ground_snap: float = 0.4

var is_sitting: bool = false
## Input gerak buatan (test otomatis, nanti klik-untuk-jalan / cutscene). ZERO = pakai keyboard.
var move_override: Vector2 = Vector2.ZERO
## Lari buatan (test otomatis / cutscene), setara menahan Shift.
var sprint_override: bool = false
## Titik kembali jika jatuh dari peta. Diatur ulang oleh scene saat spawn.
var respawn_position: Vector3
var grounded: bool = false

var _anim: AnimationPlayer
var _speed: float = 0.0    # laju horizontal searah badan (m/s), dari kecepatan fisik
var _yaw_vel: float = 0.0  # kecepatan putar badan (rad/s)
var _goal_yaw: float = 0.0  # arah tujuan yang dihaluskan (rad)
var _had_input: bool = false
var _last_origin: Vector3
var _input: Vector2 = Vector2.ZERO
var _running: bool = false

@onready var _model: Node3D = $Model


func _ready() -> void:
	add_to_group(&"player")  # dicari TouchControls (joystick) tanpa perlu tahu struktur scene
	respawn_position = global_position
	_last_origin = global_position
	_setup_materials(_model)
	_anim = _model.find_child("AnimationPlayer", true, false) as AnimationPlayer
	if _anim == null:
		push_error("Player: AnimationPlayer tidak ditemukan di model")
		return
	for anim_name: StringName in [ANIM_IDLE, ANIM_WALK, ANIM_RUN, ANIM_SIT]:
		if _anim.has_animation(anim_name):
			_anim.get_animation(anim_name).loop_mode = Animation.LOOP_LINEAR
	_anim.play(ANIM_IDLE)


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed(&"sit_toggle") and grounded:
		is_sitting = not is_sitting


## Pindahkan pemain (spawn, pintu, respawn) dan hapus momentumnya.
func teleport(pos: Vector3) -> void:
	global_position = pos
	linear_velocity = Vector3.ZERO
	angular_velocity = Vector3.ZERO
	_speed = 0.0
	_last_origin = pos


func _physics_process(delta: float) -> void:
	var input: Vector2 = Input.get_vector(&"move_left", &"move_right", &"move_forward", &"move_back")
	if move_override != Vector2.ZERO:
		input = move_override
	if input != Vector2.ZERO:
		is_sitting = false
	_input = Vector2.ZERO if is_sitting else input
	_running = Input.is_action_pressed(&"sprint") or sprint_override
	if global_position.y < -5.0:
		teleport(respawn_position)
	var prev_speed := _speed
	_speed = maxf(0.0, Vector3(linear_velocity.x, 0.0, linear_velocity.z).dot(_facing(rotation.y)))
	_update_lean((_speed - prev_speed) / maxf(delta, 1e-4), delta)
	_update_animation(_speed)


func _integrate_forces(state: PhysicsDirectBodyState3D) -> void:
	var dt := state.step
	var t := state.transform
	var v := state.linear_velocity
	if t.origin.distance_to(_last_origin) > 1.5:  # dipindah dari luar (global_position =): buang momentum
		v = Vector3.ZERO
	_last_origin = t.origin

	# --- pegas kaki: tahan badan setinggi berdiri di atas tanah, batalkan gravitasi saat berpijak
	var probe := step_height + 0.5
	var from := t.origin + Vector3.UP * probe
	var reach := probe + (ground_snap if grounded else 0.08)
	var q := PhysicsRayQueryParameters3D.create(from, from + Vector3.DOWN * reach, collision_mask, [get_rid()])
	var hit := state.get_space_state().intersect_ray(q)
	grounded = not hit.is_empty() and (hit["normal"] as Vector3).y > 0.6
	if grounded:
		var depth := minf((hit["position"] as Vector3).y - t.origin.y, step_height + 0.05)  # > 0: kaki di bawah tanah
		var w := TAU * spring_hz
		var lift := mass * (w * w * depth - 2.0 * spring_damping * w * v.y)
		v += (-state.total_gravity + Vector3.UP * lift / mass) * dt

	# --- arah tujuan: input keyboard (8 arah, melompat) dihaluskan jadi arah yang berputar mulus
	var dir := Vector3(_input.x, 0.0, _input.y).rotated(Vector3.UP, deg_to_rad(camera_yaw_deg))
	var amount := minf(dir.length(), 1.0)
	var yaw := t.basis.get_euler().y
	var h := Vector3(v.x, 0.0, v.z)
	var speed := h.length()
	var has_input := amount > 0.01
	if has_input:
		var input_yaw := atan2(dir.x, dir.z)  # depan model = +Z
		if not _had_input:
			_goal_yaw = input_yaw  # baru mulai menekan: tidak perlu dihaluskan dari arah lama
		else:
			_goal_yaw = lerp_angle(_goal_yaw, input_yaw, 1.0 - exp(-dt / maxf(input_smoothing_time, 0.001)))
	_had_input = has_input

	# --- putar badan: kecepatan putar dibatasi percepatan samping (busur melebar saat laju tinggi)
	# dan percepatan sudut (mulai/berhenti berputar halus)
	var diff := wrapf(_goal_yaw - yaw, -PI, PI) if has_input else 0.0
	var max_rate := minf(deg_to_rad(turn_rate_deg), lateral_accel / maxf(speed, 0.01))
	var target_yaw_vel := clampf(diff * turn_gain, -max_rate, max_rate)
	_yaw_vel = move_toward(_yaw_vel, target_yaw_vel, deg_to_rad(turn_accel_deg) * dt)
	state.angular_velocity = Vector3(0.0, _yaw_vel, 0.0)

	# --- traksi: maju/mundur = percepatan & rem, menyamping = cengkeram kaki (momentum lama diredam
	# bertahap -> lintasan melengkung). Belok tajam memperlambat langkah, berbalik = berputar di tempat.
	var facing := _facing(yaw)
	var target_speed := 0.0
	if has_input:
		var slow := smoothstep(deg_to_rad(slow_turn_start_deg), deg_to_rad(slow_turn_full_deg), absf(diff))
		target_speed = (run_speed if _running else walk_speed) * amount * (1.0 - 0.95 * slow)
	var along := h.dot(facing)
	var lateral := h - facing * along
	var a := acceleration if target_speed > along + 0.01 else deceleration
	var grip := lateral_grip
	if not grounded:
		a *= air_control
		grip *= air_control
	along = move_toward(along, target_speed, a * dt)
	lateral = lateral.move_toward(Vector3.ZERO, grip * dt)
	var h_new := facing * along + lateral
	v.x = h_new.x
	v.z = h_new.z
	state.linear_velocity = v


func _facing(yaw: float) -> Vector3:
	return Vector3(sin(yaw), 0.0, cos(yaw))


## Condong model (bukan badan fisik): ke dalam belokan & ke depan/belakang saat mempercepat/mengerem.
func _update_lean(accel: float, delta: float) -> void:
	var roll := clampf(-_yaw_vel * _speed * lean_turn, -lean_max_deg, lean_max_deg)
	var pitch := clampf(accel * lean_accel, -lean_max_deg * 0.6, lean_max_deg * 0.6)
	var k := clampf(8.0 * delta, 0.0, 1.0)
	_model.rotation.z = lerpf(_model.rotation.z, deg_to_rad(roll), k)
	_model.rotation.x = lerpf(_model.rotation.x, deg_to_rad(pitch), k)


## Animasi dari laju nyata (m/s); tempo = laju / laju asli animasi. Ambang jalan<->lari memakai
## histeresis agar tidak berkedip di sekitar batas.
func _update_animation(speed: float) -> void:
	if _anim == null:
		return
	var target: StringName = ANIM_IDLE
	var speed_scale: float = 1.0
	var run_at := 2.3 if _anim.current_animation != ANIM_RUN else 1.9
	if is_sitting:
		target = ANIM_SIT
	elif speed >= run_at:
		target = ANIM_RUN
		speed_scale = speed / RUN_ANIM_SPEED
	elif speed > 0.06:
		target = ANIM_WALK
		speed_scale = clampf(speed / WALK_ANIM_SPEED, 0.45, 2.2)
	elif absf(_yaw_vel) > 2.0:
		target = ANIM_WALK  # berputar di tempat: kaki tetap melangkah, bukan meluncur
		speed_scale = 0.7
	if _anim.current_animation != target:
		_anim.play(target, 0.3 if target == ANIM_RUN or _anim.current_animation == ANIM_RUN else 0.22)
	_anim.speed_scale = speed_scale


## Material karakter dari glb yang perlu diatur di Godot:
##   M_Kulit  - subsurface scattering (cahaya tembus kulit)
##   M_Rambut - helai rambut ber-alpha: alpha scissor + alpha-to-coverage (tepi halus dengan MSAA) dan
##              dua sisi. Alpha blend bawaan impor glTF salah urut antar-lapisan rambut & tanpa bayangan.
func _setup_materials(root: Node) -> void:
	for node in root.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		for i in mi.mesh.get_surface_count():
			var mat := mi.mesh.surface_get_material(i) as StandardMaterial3D
			if mat == null:
				continue
			if mat.resource_name == "M_Kulit":
				var skin := mat.duplicate() as StandardMaterial3D
				skin.subsurf_scatter_enabled = true
				skin.subsurf_scatter_strength = 0.35
				skin.subsurf_scatter_skin_mode = true
				mi.set_surface_override_material(i, skin)
			elif mat.resource_name == "M_Rambut":
				var hair := mat.duplicate() as StandardMaterial3D
				hair.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
				hair.alpha_scissor_threshold = 0.4
				hair.alpha_antialiasing_mode = BaseMaterial3D.ALPHA_ANTIALIASING_ALPHA_TO_COVERAGE
				hair.cull_mode = BaseMaterial3D.CULL_DISABLED
				mi.set_surface_override_material(i, hair)
