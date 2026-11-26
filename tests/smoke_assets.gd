extends SceneTree
## Smoke test aset 3D (headless):
##   godot --headless --path . -s res://tests/smoke_assets.gd
## Memastikan glb ter-import, animasi ada, dan collision ruangan terbentuk.

const WOMAN := "res://assets/models/characters/woman.glb"
const WOMAN_REAL := "res://assets/models/characters/woman_realistic.glb"
const ROOM := "res://assets/models/environment/room_ruang_tamu.glb"
const TEST_SCENE := "res://scenes/dev/RoomTest.tscn"
const KAMPUNG_SCENE := "res://scenes/world/Kampung.tscn"
const INTERIOR_SCENE := "res://scenes/interiors/RuangTamu.tscn"
const MAP := "res://assets/models/world/kampung_sukamaju.glb"
const MAP_LAYOUT := "res://data/maps/kampung_sukamaju.json"
const PALETTE_MAT := "res://assets/materials/m_palette.tres"
const REQUIRED_ANIMS: Array[StringName] = [&"Idle", &"Walk", &"Sit_Emok"]
const REQUIRED_BODIES: Array[String] = ["Floor", "Walls", "Meja", "Bufet", "Bench"]

var _failed: int = 0


func _initialize() -> void:
	_check_woman()
	_check_woman_realistic()
	_check_room()
	_check_map()
	_check_scene()
	print("SMOKE %s (%d gagal)" % ["OK" if _failed == 0 else "FAILED", _failed])
	quit(1 if _failed > 0 else 0)


func _expect(cond: bool, msg: String) -> void:
	if cond:
		print("  ok   ", msg)
	else:
		_failed += 1
		printerr("  FAIL ", msg)


func _check_woman() -> void:
	print("woman.glb")
	var scene := load(WOMAN) as PackedScene
	_expect(scene != null, "bisa di-load")
	if scene == null:
		return
	var root := scene.instantiate()
	var anim := root.find_child("AnimationPlayer", true, false) as AnimationPlayer
	_expect(anim != null, "punya AnimationPlayer")
	if anim:
		for a: StringName in REQUIRED_ANIMS:
			_expect(anim.has_animation(a), "animasi %s" % a)
	var skeletons := root.find_children("*", "Skeleton3D", true, false)
	_expect(skeletons.size() == 1, "satu Skeleton3D")
	if skeletons.size() == 1:
		_expect((skeletons[0] as Skeleton3D).get_bone_count() == 18, "18 tulang")
	var meshes := root.find_children("*", "MeshInstance3D", true, false)
	_expect(meshes.size() == 1, "satu MeshInstance3D")
	if meshes.size() == 1:
		var mat := (meshes[0] as MeshInstance3D).mesh.surface_get_material(0)
		_expect(mat != null and mat.resource_path == PALETTE_MAT, "material bersama m_palette.tres")
	if anim:
		for a: StringName in REQUIRED_ANIMS:
			if anim.has_animation(a):
				_expect(anim.get_animation(a).loop_mode == Animation.LOOP_LINEAR, "%s looping" % a)
	root.free()


func _check_room() -> void:
	print("room_ruang_tamu.glb")
	var scene := load(ROOM) as PackedScene
	_expect(scene != null, "bisa di-load")
	if scene == null:
		return
	var root := scene.instantiate()
	var bodies := root.find_children("*", "StaticBody3D", true, false)
	var names: Array[String] = []
	for b in bodies:
		names.append(String(b.get_parent().name))
	print("    static bodies: ", names)
	for want in REQUIRED_BODIES:
		var found := false
		for n in names:
			if n.begins_with(want):
				found = true
		_expect(found, "collision %s" % want)
	root.free()


func _check_scene() -> void:
	for path: String in [TEST_SCENE, KAMPUNG_SCENE, INTERIOR_SCENE]:
		print(path.get_file())
		var scene := load(path) as PackedScene
		_expect(scene != null, "bisa di-load")
		if scene == null:
			continue
		var root := scene.instantiate()
		_expect(root.get_node_or_null("Player") is CharacterBody3D, "Player CharacterBody3D")
		_expect(root.get_node_or_null("IsoCamera/Camera3D") is Camera3D, "IsoCamera")
		root.free()


func _check_map() -> void:
	print("kampung_sukamaju.glb")
	var scene := load(MAP) as PackedScene
	_expect(scene != null, "bisa di-load")
	if scene:
		var root := scene.instantiate()
		var bodies := root.find_children("*", "StaticBody3D", true, false)
		var names: Array[String] = []
		for b in bodies:
			names.append(String(b.get_parent().name if b.get_parent() != root else b.name))
		print("    static bodies: ", names)
		_expect(bodies.size() >= 2, "collision ground + bangunan (%d body)" % bodies.size())
		var meshes := root.find_children("*", "MeshInstance3D", true, false)
		_expect(meshes.size() >= 40, "%d mesh (bangunan, alam, jalan)" % meshes.size())
		var bad_mat := 0
		for m: MeshInstance3D in meshes:
			for s in m.mesh.get_surface_count():
				var mat := m.mesh.surface_get_material(s)
				if mat == null or mat.resource_path != PALETTE_MAT:
					bad_mat += 1
		_expect(bad_mat == 0, "semua surface memakai m_palette.tres")
		root.free()

	print("kampung_sukamaju.json")
	var layout := FileAccess.get_file_as_string(MAP_LAYOUT)
	var data: Variant = JSON.parse_string(layout)
	_expect(data is Dictionary, "JSON valid")
	if not data is Dictionary:
		return
	var buildings: Array = data["buildings"]
	_expect(int(data["grid"]) == 40, "grid 40 x 40")
	_expect(buildings.size() >= 30, "%d bangunan" % buildings.size())
	var half: float = float(data["size_m"]) / 2.0
	var inside := true
	var interiors := 0
	var types := {}
	for b: Dictionary in buildings:
		var d: Array = b["door"]
		inside = inside and absf(d[0]) <= half and absf(d[2]) <= half
		types[b["type"]] = true
		if b.has("interior"):
			interiors += 1
			_expect(ResourceLoader.exists(b["interior"]), "interior %s ada" % b["interior"])
	_expect(inside, "semua pintu di dalam peta")
	_expect(interiors == 1, "satu bangunan bisa dimasuki (rumah ketua)")
	for t in ["rumah", "rumah_ketua", "kantor", "warung", "masjid", "pos_ronda", "gapura"]:
		_expect(types.has(t), "ada %s" % t)


func _check_woman_realistic() -> void:
	print("woman_realistic.glb (karakter utama)")
	var scene := load(WOMAN_REAL) as PackedScene
	_expect(scene != null, "bisa di-load")
	if scene == null:
		return
	var root := scene.instantiate()
	var anim := root.find_child("AnimationPlayer", true, false) as AnimationPlayer
	_expect(anim != null, "punya AnimationPlayer")
	if anim:
		for a: StringName in REQUIRED_ANIMS:
			_expect(anim.has_animation(a), "animasi %s" % a)
	var skeletons := root.find_children("*", "Skeleton3D", true, false)
	_expect(skeletons.size() == 1 and (skeletons[0] as Skeleton3D).get_bone_count() == 53, "rig game_engine 53 tulang")
	var skin_ok := false
	var hijab_ok := false
	for node in root.find_children("*", "MeshInstance3D", true, false):
		var mesh := (node as MeshInstance3D).mesh
		for i in mesh.get_surface_count():
			var mat := mesh.surface_get_material(i) as StandardMaterial3D
			if mat and mat.resource_name == "M_Kulit":
				skin_ok = mat.albedo_texture != null
			if mat and mat.resource_name == "M_Hijab":
				hijab_ok = mat.albedo_texture != null and mat.normal_enabled
	_expect(skin_ok, "kulit bertekstur (M_Kulit)")
	_expect(hijab_ok, "hijab bertekstur + normal map (M_Hijab)")
	var player := (load("res://scenes/characters/Player.tscn") as PackedScene).instantiate()
	var model := player.get_node("Model")
	_expect(model.scene_file_path == WOMAN_REAL, "Player memakai karakter realistis")
	player.free()
	root.free()
