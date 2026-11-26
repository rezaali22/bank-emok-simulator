class_name GrassField
extends Node3D
## Rumput 3D dari peta ASCII yang sama dengan peta glb.
## MultiMesh per chunk (chunk_cells x chunk_cells sel) agar frustum culling bekerja.

@export_file("*.json") var layout_path: String = "res://data/maps/kampung_sukamaju.json"
## Rumpun rumput per m² untuk tiap karakter peta.
@export var density: Dictionary = {",": 7.0, "T": 6.0, "Y": 6.0, "b": 6.0, "o": 5.0, ".": 3.0, "L": 0.3}
@export var ground_height: float = 0.06
@export var chunk_cells: int = 8
@export var blades_per_tuft: int = 11
@export var random_seed: int = 7
@export var shader: Shader = preload("res://assets/shaders/grass.gdshader")

var instance_count: int = 0


func _ready() -> void:
	add_to_group(&"grass_field")
	build()


func build() -> void:
	for child in get_children():
		child.queue_free()
	instance_count = 0
	var layout: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(layout_path))
	var rows := _load_rows(String(layout["source"]))
	var n := rows.size()
	var cell: float = float(layout["cell_size"])

	var mesh := _make_tuft_mesh()
	var mat := ShaderMaterial.new()
	mat.shader = shader
	mesh.surface_set_material(0, mat)

	var rng := RandomNumberGenerator.new()
	rng.seed = random_seed
	var chunks: Dictionary = {}  # Vector2i -> [Array[Transform3D], Array[Color]]
	for r in n:
		for c in n:
			var ch := rows[r][c]
			if not density.has(ch):
				continue
			var expected: float = float(density[ch]) * cell * cell
			var count := int(expected) + (1 if rng.randf() < expected - int(expected) else 0)
			var x0 := (c - n / 2.0) * cell
			var z0 := (r - n / 2.0) * cell
			var key := Vector2i(c / chunk_cells, r / chunk_cells)
			if not chunks.has(key):
				chunks[key] = [[], []]
			for i in count:
				var pos := Vector3(x0 + rng.randf() * cell, ground_height, z0 + rng.randf() * cell)
				var s := rng.randf_range(0.7, 1.35)
				var basis := Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(s, s * rng.randf_range(0.8, 1.3), s))
				chunks[key][0].append(Transform3D(basis, pos))
				var v := rng.randf_range(0.82, 1.12)
				chunks[key][1].append(Color(v * rng.randf_range(0.95, 1.05), v, v * rng.randf_range(0.85, 1.0)))

	for key: Vector2i in chunks:
		var xforms: Array = chunks[key][0]
		if xforms.is_empty():
			continue
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_colors = true
		mm.mesh = mesh
		mm.instance_count = xforms.size()
		for i in xforms.size():
			mm.set_instance_transform(i, xforms[i])
			mm.set_instance_color(i, chunks[key][1][i])
		var mmi := MultiMeshInstance3D.new()
		mmi.name = "Grass_%d_%d" % [key.x, key.y]
		mmi.multimesh = mm
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(mmi)
		instance_count += xforms.size()


static func _load_rows(path: String) -> PackedStringArray:
	var rows := PackedStringArray()
	for line in FileAccess.get_file_as_string(path).split("\n"):
		var l := line.strip_edges(false, true)
		if l.is_empty() or l.begins_with("#"):
			continue
		rows.append(l)
	return rows


func _make_tuft_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rng := RandomNumberGenerator.new()
	rng.seed = random_seed + 1
	for b in blades_per_tuft:
		var a := rng.randf() * TAU
		var right := Vector3(cos(a), 0.0, sin(a))
		var facing := Vector3(-sin(a), 0.0, cos(a))
		var root := Vector3(rng.randf_range(-0.11, 0.11), 0.0, rng.randf_range(-0.11, 0.11))
		var h := rng.randf_range(0.1, 0.34)
		var w := rng.randf_range(0.016, 0.028)
		var lean := facing * rng.randf_range(0.03, 0.12)
		# sebagian helai ujungnya kering (kuning), sisanya hijau dengan sedikit variasi
		var blade_col := Color(1.25, 1.12, 0.7) if rng.randf() < 0.18 else Color.WHITE * rng.randf_range(0.85, 1.05)
		var p := [
			root - right * w * 0.5, root + right * w * 0.5,
			root - right * w * 0.32 + Vector3.UP * h * 0.55 + lean * 0.4,
			root + right * w * 0.32 + Vector3.UP * h * 0.55 + lean * 0.4,
			root + Vector3.UP * h + lean,
		]
		var uv_y := [0.0, 0.0, 0.55, 0.55, 1.0]
		for tri: Array in [[0, 1, 3], [0, 3, 2], [2, 3, 4]]:
			for idx: int in tri:
				st.set_normal(facing)
				st.set_color(blade_col)
				st.set_uv(Vector2(0.5, uv_y[idx]))
				st.add_vertex(p[idx])
	return st.commit()
