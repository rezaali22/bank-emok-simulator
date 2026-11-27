class_name Motor
extends RefCounted
## Motor parkir di kampung. Model: res://assets/models/vehicles/motor_<jenis>.glb (dibangun
## tools/blender/build_motor.py), satu permukaan "cat bodi" (material M_Cat_Motor) yang warnanya dipilih per motor
## dari 5 warna cat (assets/materials/vehicles/cat_<warna>.tres). Node "Kemudi" = setang + garpu + roda depan,
## sumbu Y lokalnya = sumbu kemudi.
##
## Data penempatan (layout peta, diundi tools/blender/bemok/props.py parked_motor):
##   {type, color, owner, position [x,y,z], yaw, lean, steer}   (sudut dalam radian)

const TYPES: Array[String] = ["matic_kecil", "matic_sporty", "skuter_modern", "skuter_klasik", "sport_naked",
	"sport_fairing"]
const COLORS: Array[String] = ["hitam", "putih", "abu", "silver", "cokelat"]
const PAINT_SURFACE := "M_Cat_Motor"
## Jarak pandang maksimum (m); di luar ini motor tidak digambar (hemat GPU, terutama di HP).
const VISIBLE_RANGE := 90.0

static var _scenes: Dictionary = {}
static var _paints: Dictionary = {}


static func scene(kind: String) -> PackedScene:
	if not _scenes.has(kind):
		_scenes[kind] = load("res://assets/models/vehicles/motor_%s.glb" % kind)
	return _scenes[kind]


static func paint_material(color: String) -> Material:
	if not _paints.has(color):
		_paints[color] = load("res://assets/materials/vehicles/cat_%s.tres" % color)
	return _paints[color]


## Pasang satu motor parkir dari data layout. Return null bila jenisnya tidak dikenal.
static func spawn(data: Dictionary) -> Node3D:
	var kind := String(data.get("type", ""))
	var ps := scene(kind) if kind in TYPES else null
	if ps == null:
		push_error("Motor: jenis tidak dikenal '%s'" % kind)
		return null
	var m := ps.instantiate() as Node3D
	m.name = "Motor_%s" % String(data.get("owner", kind))
	var p: Array = data.get("position", [0, 0, 0])
	m.position = Vector3(p[0], p[1], p[2])
	# urutan Euler bawaan Godot YXZ: miring (sumbu X lokal, ke kiri = -Z lokal) lalu arah hadap (Y)
	m.rotation = Vector3(-float(data.get("lean", 0.0)), float(data.get("yaw", 0.0)), 0.0)
	paint(m, String(data.get("color", COLORS[0])))
	steer(m, float(data.get("steer", 0.0)))
	for gi in m.find_children("*", "GeometryInstance3D", true, false):
		(gi as GeometryInstance3D).visibility_range_end = VISIBLE_RANGE
		(gi as GeometryInstance3D).visibility_range_end_margin = 8.0
		(gi as GeometryInstance3D).visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF
	return m


## Ganti warna cat bodi (permukaan bermaterial M_Cat_Motor) semua mesh di bawah `node`.
static func paint(node: Node, color: String) -> void:
	var mat := paint_material(color if color in COLORS else COLORS[0])
	for n in node.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		for i in mi.mesh.get_surface_count():
			var sm := mi.mesh.surface_get_material(i)
			if sm != null and sm.resource_name == PAINT_SURFACE:
				mi.set_surface_override_material(i, mat)


## Belokkan setang (radian, positif = ke kiri) di sumbu kemudi.
static func steer(node: Node, angle: float) -> void:
	var k := node.find_child("Kemudi", true, false) as Node3D
	if k != null and angle != 0.0:
		k.rotate_object_local(Vector3.UP, angle)
