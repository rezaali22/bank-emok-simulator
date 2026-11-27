class_name Mobil
extends RefCounted
## Mobil parkir di kampung. Model: res://assets/models/vehicles/mobil_<jenis>.glb (tools/blender/build_mobil.py,
## dari model sumber CC BY 4.0 — kredit di CREDITS.md). Cat bodi memakai material & 5 warna yang sama dengan motor
## (Motor.paint). Collision-nya sudah ada di mesh peta.
##
## Data penempatan (layout peta, tools/blender/build_map_kampung.py build_parking):
##   {type, color, owner, position [x,y,z], yaw}   (sudut dalam radian)

const TYPES: Array[String] = ["mpv"]
const VISIBLE_RANGE := 140.0

static var _scenes: Dictionary = {}


static func scene(kind: String) -> PackedScene:
	if not _scenes.has(kind):
		_scenes[kind] = load("res://assets/models/vehicles/mobil_%s.glb" % kind)
	return _scenes[kind]


static func spawn(data: Dictionary) -> Node3D:
	var kind := String(data.get("type", ""))
	var ps := scene(kind) if kind in TYPES else null
	if ps == null:
		push_error("Mobil: jenis tidak dikenal '%s'" % kind)
		return null
	var m := ps.instantiate() as Node3D
	m.name = "Mobil_%s" % String(data.get("owner", kind))
	var p: Array = data.get("position", [0, 0, 0])
	m.position = Vector3(p[0], p[1], p[2])
	m.rotation.y = float(data.get("yaw", 0.0))
	Motor.paint(m, String(data.get("color", Motor.COLORS[0])))
	for gi in m.find_children("*", "GeometryInstance3D", true, false):
		(gi as GeometryInstance3D).visibility_range_end = VISIBLE_RANGE
		(gi as GeometryInstance3D).visibility_range_end_margin = 10.0
		(gi as GeometryInstance3D).visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF
	return m
