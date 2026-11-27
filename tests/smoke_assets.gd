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
const BARK_MAT := "res://assets/materials/m_bark.tres"
const FOLIAGE_MAT := "res://assets/materials/m_foliage.tres"
const GLASS_MAT := "res://assets/materials/m_glass.tres"
const MOTOR_MAT := "res://assets/materials/vehicles/m_motor.tres"
const REQUIRED_ANIMS: Array[StringName] = [&"Idle", &"Walk", &"Sit_Emok"]
## Karakter pemain (realistis) juga butuh lari (Shift).
const PLAYER_ANIMS: Array[StringName] = [&"Idle", &"Walk", &"Run", &"Sit_Emok"]
const REQUIRED_BODIES: Array[String] = ["Floor", "Walls", "Meja", "Bufet", "Bench"]

var _failed: int = 0


func _initialize() -> void:
	_check_woman()
	_check_woman_realistic()
	_check_room()
	_check_map()
	_check_motors()
	_check_scene()
	print("SMOKE %s (%d gagal)" % ["OK" if _failed == 0 else "FAILED", _failed])
	quit(1 if _failed > 0 else 0)


## Siklus langkah mulus: semua kunci per frame tersimpan (tidak dibuang importer/exporter), tidak ada
## pose tertahan di sambungan loop, dan bahu/lengan/dada/panggul bergerak semulus sinus.
## Rasio = percepatan sudut maks / (kecepatan sudut maks x frekuensi langkah); sinus murni = 1.
func _check_gait(a: Animation, skel: Skeleton3D, name: StringName) -> void:
	var fps := 30.0
	var frames := roundi(a.length * fps)
	var tracks := {}
	var keys_ok := true
	for i in a.get_track_count():
		if a.track_get_type(i) == Animation.TYPE_ROTATION_3D:
			var bone := String(a.track_get_path(i)).get_slice(":", 1)
			tracks[bone] = i
			if bone in ["pelvis", "clavicle_l", "upperarm_l", "hand_l"]:
				keys_ok = keys_ok and a.track_get_key_count(i) == frames + 1
	_expect(keys_ok, "%s: 1 kunci per frame tersimpan (%d frame)" % [name, frames])
	var worst := 0.0
	var worst_bone := ""
	var omega := TAU / a.length
	for bone in ["pelvis", "spine_03", "clavicle_l", "upperarm_l", "lowerarm_l"]:
		var bi := skel.find_bone(bone)
		var qs: Array[Quaternion] = []
		for f in frames * 2 + 2:  # dua siklus: sambungan loop ikut terukur
			qs.append(_bone_global(skel, a, tracks, bi, fmod(f / fps, a.length)))
		var max_w := 0.0
		var max_acc := 0.0
		var prev := Vector3.ZERO
		for f in range(1, qs.size()):
			var dq := (qs[f] * qs[f - 1].inverse()).normalized()
			if dq.w < 0.0:
				dq = -dq
			var ang := 2.0 * acos(clampf(dq.w, -1.0, 1.0))
			var w := Vector3(dq.x, dq.y, dq.z).normalized() * ang * fps if ang > 1e-6 else Vector3.ZERO
			if f > 1:
				max_acc = maxf(max_acc, (w - prev).length() * fps)
			max_w = maxf(max_w, w.length())
			prev = w
		var ratio := max_acc / maxf(max_w * omega, 1e-4)
		if ratio > worst:
			worst = ratio
			worst_bone = bone
	_expect(worst < 1.3, "%s: gerak tubuh mulus, tanpa sentakan (terburuk %s %.2f, sinus = 1)" % [name, worst_bone, worst])


func _bone_global(skel: Skeleton3D, a: Animation, tracks: Dictionary, bi: int, t: float) -> Quaternion:
	var q := Quaternion.IDENTITY
	while bi >= 0:
		var local := skel.get_bone_rest(bi).basis.get_rotation_quaternion()
		var bone := skel.get_bone_name(bi)
		if tracks.has(bone):
			local = a.rotation_track_interpolate(tracks[bone], t)
		q = local * q
		bi = skel.get_bone_parent(bi)
	return q


## Rata-rata bobot angin (UV2.y): batang dekat tanah (< 0.25 m), seluruh batang, seluruh daun.
func _wind_weights(mesh: Mesh) -> Dictionary:
	var out := {"bark_base": 0.0, "bark": 0.0, "foliage": 0.0}
	var n := {"bark_base": 0, "bark": 0, "foliage": 0}
	for s in mesh.get_surface_count():
		var arr := mesh.surface_get_arrays(s)
		var verts: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
		var uv2: PackedVector2Array = arr[Mesh.ARRAY_TEX_UV2]
		var is_bark := mesh.surface_get_material(s).resource_path == BARK_MAT
		for i in verts.size():
			var key := "bark" if is_bark else "foliage"
			out[key] += uv2[i].y
			n[key] += 1
			if is_bark and verts[i].y < 0.25:
				out["bark_base"] += uv2[i].y
				n["bark_base"] += 1
	for k: String in out:
		out[k] = out[k] / maxi(n[k], 1)
	return out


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
		_expect(root.get_node_or_null("Player") is RigidBody3D, "Player RigidBody3D")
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
		var glass := 0
		for m: MeshInstance3D in meshes:
			for s in m.mesh.get_surface_count():
				var mat := m.mesh.surface_get_material(s)
				if mat == null or not mat.resource_path in [PALETTE_MAT, BARK_MAT, FOLIAGE_MAT, GLASS_MAT]:
					bad_mat += 1
				elif mat.resource_path == GLASS_MAT:
					glass += 1
		_expect(bad_mat == 0, "semua surface memakai m_palette / m_bark / m_foliage / m_glass")
		_expect(glass >= 30, "%d bangunan berkaca jendela (m_glass)" % glass)
		for veg_name in ["Alam", "Latar_Pohon"]:
			var veg := root.find_child(veg_name, true, false) as MeshInstance3D
			var paths: Array[String] = []
			var uv2 := true
			if veg:
				for s in veg.mesh.get_surface_count():
					paths.append(veg.mesh.surface_get_material(s).resource_path)
					uv2 = uv2 and (veg.mesh.surface_get_format(s) & Mesh.ARRAY_FORMAT_TEX_UV2) != 0
			_expect(BARK_MAT in paths and FOLIAGE_MAT in paths and uv2,
				"%s: batang (m_bark) + daun (m_foliage) dengan UV2" % veg_name)
			if veg and uv2:
				# bobot angin (UV2.y): pangkal batang diam, daun bergoyang (exporter glTF membalik V)
				var w := _wind_weights(veg.mesh)
				_expect(w["bark_base"] < 0.05 and w["foliage"] > 0.3 and w["foliage"] > w["bark"] * 3.0,
					"%s: angin hanya menggoyang daun (pangkal batang %.2f, batang %.2f, daun %.2f)"
					% [veg_name, w["bark_base"], w["bark"], w["foliage"]])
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


## Motor parkir: 6 jenis, tiap jenis bisa dicat 5 warna, setang berbelok di sumbu kemudi; tiap rumah punya motor.
func _check_motors() -> void:
	for kind in Motor.TYPES:
		print("motor_%s.glb" % kind)
		var scene := Motor.scene(kind)
		_expect(scene != null, "bisa di-load")
		if scene == null:
			continue
		var root := scene.instantiate() as Node3D
		var body := root.find_child("Bodi", true, false) as MeshInstance3D
		var steer := root.find_child("Kemudi", true, false) as MeshInstance3D
		_expect(body != null and steer != null and steer.get_parent() == body, "node Bodi + Kemudi (anak Bodi)")
		var paint := 0
		var bad := 0
		var lo := Vector3.INF
		var hi := -Vector3.INF
		for n in root.find_children("*", "MeshInstance3D", true, false):
			var mi := n as MeshInstance3D
			var xf := mi.transform if mi == body else body.transform * mi.transform
			for v in mi.mesh.get_faces():
				var w: Vector3 = xf * v
				lo = lo.min(w)
				hi = hi.max(w)
			for i in mi.mesh.get_surface_count():
				var mat := mi.mesh.surface_get_material(i)
				if mat != null and mat.resource_name == Motor.PAINT_SURFACE:
					paint += 1
				elif mat == null or mat.resource_path != MOTOR_MAT:
					bad += 1
		_expect(paint >= 1 and bad == 0, "material atlas m_motor + permukaan cat bodi")
		var size := hi - lo
		_expect(size.x > 1.7 and size.x < 2.25 and size.y > 1.0 and size.y < 1.45 and lo.y > -0.01,
			"ukuran nyata %.2f x %.2f x %.2f m, ban di tanah" % [size.x, size.y, size.z])
		var colors_ok := true
		for color in Motor.COLORS:
			Motor.paint(root, color)
			for n in [body, steer]:
				var mi := n as MeshInstance3D
				for i in mi.mesh.get_surface_count():
					var mat := mi.mesh.surface_get_material(i)
					if mat != null and mat.resource_name == Motor.PAINT_SURFACE:
						var o := mi.get_surface_override_material(i)
						colors_ok = colors_ok and o != null and o.resource_path.ends_with("cat_%s.tres" % color)
		_expect(colors_ok, "5 warna cat: %s" % ", ".join(Motor.COLORS))
		var axis := steer.transform.basis.y
		_expect(axis.x < -0.3 and axis.y > 0.8, "sumbu kemudi miring ke belakang (rake %.0f derajat)"
			% rad_to_deg(atan2(-axis.x, axis.y)))
		root.free()

	print("motor di layout kampung")
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(MAP_LAYOUT))
	if not data is Dictionary:
		return
	var motors: Array = data.get("motors", [])
	var owners := {}
	var valid := true
	var half: float = float(data["size_m"]) / 2.0
	for m: Dictionary in motors:
		owners[m["owner"]] = int(owners.get(m["owner"], 0)) + 1
		var p: Array = m["position"]
		valid = valid and m["type"] in Motor.TYPES and m["color"] in Motor.COLORS and absf(p[0]) < half \
			and absf(p[2]) < half and absf(float(m["lean"])) < 0.3
	_expect(valid, "%d motor: jenis & warna dikenal, di dalam peta" % motors.size())
	var without: Array[String] = []
	for b: Dictionary in data["buildings"]:
		if b["type"] in ["rumah", "rumah_ketua"] and not owners.has(b["id"]):
			without.append(b["id"])
	_expect(without.is_empty(), "setiap rumah punya motor%s" % ("" if without.is_empty() else " (tanpa: %s)" % without))

	# mobil: model hasil konversi (bentuk & ukuran nyata), bisa dicat 5 warna, parkir di lahan parkir
	for kind in Mobil.TYPES:
		print("mobil_%s.glb" % kind)
		var ps := Mobil.scene(kind)
		_expect(ps != null, "bisa di-load")
		if ps == null:
			continue
		var car := ps.instantiate() as Node3D
		var lo := Vector3.INF
		var hi := -Vector3.INF
		var paint := 0
		for n in car.find_children("*", "MeshInstance3D", true, false):
			var mi := n as MeshInstance3D
			for v in mi.mesh.get_faces():
				var w: Vector3 = mi.transform * v
				lo = lo.min(w)
				hi = hi.max(w)
			for i in mi.mesh.get_surface_count():
				var mat := mi.mesh.surface_get_material(i)
				if mat != null and mat.resource_name == Motor.PAINT_SURFACE:
					paint += 1
		var size := hi - lo
		_expect(paint >= 1, "permukaan cat bodi (5 warna)")
		_expect(size.x > 3.8 and size.x < 5.2 and size.y > 1.4 and size.y < 2.0 and lo.y > -0.02,
			"ukuran nyata %.2f x %.2f x %.2f m, ban di tanah" % [size.x, size.y, size.z])
		car.free()
	var cars: Array = data.get("cars", [])
	var cars_ok := cars.size() >= 3
	for c: Dictionary in cars:
		cars_ok = cars_ok and c["type"] in Mobil.TYPES and c["color"] in Motor.COLORS
	_expect(cars_ok, "%d mobil parkir, jenis & warna dikenal" % cars.size())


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
		for a: StringName in PLAYER_ANIMS:
			_expect(anim.has_animation(a), "animasi %s" % a)
	var skeletons := root.find_children("*", "Skeleton3D", true, false)
	_expect(skeletons.size() == 1 and (skeletons[0] as Skeleton3D).get_bone_count() == 53, "rig game_engine 53 tulang")
	if anim and skeletons.size() == 1:
		for a: StringName in [&"Walk", &"Run"]:
			_check_gait(anim.get_animation(a), skeletons[0] as Skeleton3D, a)
	var skin_ok := false
	var hair_ok := false
	var uniform_ok := false
	for node in root.find_children("*", "MeshInstance3D", true, false):
		var mesh := (node as MeshInstance3D).mesh
		for i in mesh.get_surface_count():
			var mat := mesh.surface_get_material(i) as StandardMaterial3D
			if mat and mat.resource_name == "M_Kulit":
				skin_ok = mat.albedo_texture != null
			if mat and mat.resource_name == "M_Rambut":
				hair_ok = mat.albedo_texture != null and mat.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED
			if mat and mat.resource_name == "M_Seragam":
				uniform_ok = mat.albedo_texture != null and mat.normal_enabled
	_expect(skin_ok, "kulit bertekstur (M_Kulit)")
	_expect(hair_ok, "rambut bertekstur ber-alpha (M_Rambut)")
	_expect(uniform_ok, "kemeja seragam bertekstur + normal map (M_Seragam)")
	var player := (load("res://scenes/characters/Player.tscn") as PackedScene).instantiate()
	var model := player.get_node("Model")
	_expect(model.scene_file_path == WOMAN_REAL, "Player memakai karakter realistis")
	player.free()
	root.free()
