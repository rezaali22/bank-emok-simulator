class_name GrassField
extends Node3D
## Rumput 3D dari peta ASCII yang sama dengan peta glb: rumpun = 3 kartu ber-alpha (helai foto, layer 3
## atlas foliage_albedo) yang condong ke luar, disebar per sel. MultiMesh per chunk.
## LOD di sekitar pemain (bukan kamera, agar sama untuk mode isometrik & orang ketiga):
##   - chunk di luar radius disembunyikan; kerapatan (visible_instance_count, urutan instance diacak)
##     turun dengan jarak, zoom isometrik, dan preset grafis (set_quality, dipanggil DayLighting)
##   - grass.gdshader mengecilkan rumpun ke tanah di tepi radius, jadi batasnya tidak terlihat meletup

@export_file("*.json") var layout_path: String = "res://data/maps/kampung_sukamaju.json"
## Rumpun per m² (kerapatan penuh = preset Tinggi) untuk tiap karakter peta.
@export var density: Dictionary = {",": 24.0, "T": 18.0, "Y": 18.0, "b": 18.0, "o": 16.0, ".": 13.0, "L": 0.4}
@export var ground_height: float = 0.06
@export var chunk_cells: int = 4
@export var random_seed: int = 7
@export var material: ShaderMaterial = preload("res://assets/materials/m_grass.tres")
@export var player_path: NodePath = ^"../Player"

@export_group("Rumpun")
@export var cards_per_clump: int = 4
@export var card_width: float = 0.45
@export var card_height: float = 0.22
@export var card_lean_deg: float = 14.0
@export var card_offset: float = 0.05

@export_group("LOD")
## Radius rumput dari pemain (m). Mode isometrik: diperbesar mengikuti zoom.
@export var radius: float = 26.0
@export var full_density_radius: float = 12.0
@export var far_density: float = 0.5
## Pengali kerapatan per preset: Rendah, Sedang, Tinggi (0 = rumput mati).
@export var quality_density: Array[float] = [0.0, 0.85, 1.0]

var instance_count: int = 0
var _chunks: Array[Dictionary] = []  # {mm: MultiMesh, node: MultiMeshInstance3D, rect: Rect2, count: int}
var _density_scale: float = 1.0
var _player: Node3D
var _lod_key: Vector4 = Vector4(INF, INF, INF, INF)


func _ready() -> void:
	add_to_group(&"grass_field")
	_player = get_node_or_null(player_path) as Node3D
	build()
	set_quality(DayLighting.quality)


## Dipanggil DayLighting.apply() saat preset grafis berganti.
func set_quality(q: int) -> void:
	_density_scale = quality_density[clampi(q, 0, quality_density.size() - 1)]
	visible = _density_scale > 0.0
	_lod_key = Vector4(INF, INF, INF, INF)


func _process(_delta: float) -> void:
	if not visible:
		return
	var focus := _player.global_position if _player else Vector3.ZERO
	var r := radius
	var zoom_k := 1.0
	var cam := get_tree().get_first_node_in_group(&"iso_camera") as IsoCamera
	if cam and cam.mode == IsoCamera.Mode.ISO:
		r = maxf(radius, cam.zoom * 1.05 + 6.0)
		zoom_k = clampf(16.0 / cam.zoom, 0.35, 1.0)  # zoom jauh: rumpun kecil di layar, cukup lebih jarang
	material.set_shader_parameter(&"focus", focus)
	material.set_shader_parameter(&"pusher", focus)
	material.set_shader_parameter(&"fade_start", r - 7.0)
	material.set_shader_parameter(&"fade_end", r)
	var key := Vector4(focus.x, focus.z, r, zoom_k * _density_scale)
	if absf(key.x - _lod_key.x) + absf(key.y - _lod_key.y) < 1.0 and key.z == _lod_key.z and key.w == _lod_key.w:
		return
	_lod_key = key
	var f2 := Vector2(focus.x, focus.z)
	for ch in _chunks:
		var rect: Rect2 = ch["rect"]
		var nearest := f2.clamp(rect.position, rect.end)
		var d_near := f2.distance_to(nearest)
		var node: MultiMeshInstance3D = ch["node"]
		node.visible = d_near < r
		if node.visible:
			var d := f2.distance_to(rect.get_center())
			var k := lerpf(1.0, far_density, smoothstep(full_density_radius, r, d)) * zoom_k * _density_scale
			(ch["mm"] as MultiMesh).visible_instance_count = int(ceil(int(ch["count"]) * k))


func build() -> void:
	for child in get_children():
		child.queue_free()
	_chunks.clear()
	instance_count = 0
	var layout: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(layout_path))
	var rows := _load_rows(String(layout["source"]))
	var n := rows.size()
	var cell: float = float(layout["cell_size"])

	var mesh := _make_clump_mesh()
	mesh.surface_set_material(0, material)

	var rng := RandomNumberGenerator.new()
	rng.seed = random_seed
	var chunks: Dictionary = {}  # Vector2i -> Array[Array] (transform, color, custom)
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
				chunks[key] = []
			# grid ber-jitter (bukan acak murni): hamparan rata tanpa petak botak. Slot diacak agar slot
			# sisa (count < g*g) tersebar, bukan satu baris kosong di tepi tiap sel.
			var g := maxi(1, int(ceil(sqrt(float(count)))))
			var slots := range(g * g)
			for i in range(slots.size() - 1, 0, -1):
				var j := rng.randi_range(0, i)
				var tmp: int = slots[i]
				slots[i] = slots[j]
				slots[j] = tmp
			for i in count:
				var gx := (float(slots[i] % g) + rng.randf()) / g
				var gz := (float(slots[i] / g) + rng.randf()) / g
				var pos := Vector3(x0 + gx * cell, ground_height, z0 + gz * cell)
				var s := rng.randf_range(0.8, 1.2)
				var tilt := Basis(Vector3(rng.randf_range(-1, 1), 0, rng.randf_range(-1, 1)).normalized(), rng.randf_range(0.0, 0.25))
				var basis := (tilt * Basis(Vector3.UP, rng.randf() * TAU)).scaled(Vector3(s, s * rng.randf_range(0.85, 1.2), s))  # tinggi rata: hamparan seperti karpet
				var v := rng.randf_range(0.85, 1.12)
				var col := Color(v * rng.randf_range(0.94, 1.06), v, v * rng.randf_range(0.88, 1.04))
				var custom := Color(float(rng.randi() % 4), 0.5 * float(rng.randi() % 2), float(rng.randi() % 2), 0.0)
				chunks[key].append([Transform3D(basis, pos), col, custom])

	var size := chunk_cells * cell
	for key: Vector2i in chunks:
		var items: Array = chunks[key]
		if items.is_empty():
			continue
		# urutan acak: visible_instance_count memotong merata di seluruh chunk, bukan per sel
		for i in range(items.size() - 1, 0, -1):
			var j := rng.randi_range(0, i)
			var tmp: Array = items[i]
			items[i] = items[j]
			items[j] = tmp
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_colors = true
		mm.use_custom_data = true
		mm.mesh = mesh
		mm.instance_count = items.size()
		for i in items.size():
			mm.set_instance_transform(i, items[i][0])
			mm.set_instance_color(i, items[i][1])
			mm.set_instance_custom_data(i, items[i][2])
		var mmi := MultiMeshInstance3D.new()
		mmi.name = "Grass_%d_%d" % [key.x, key.y]
		mmi.multimesh = mm
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(mmi)
		var origin := Vector2((key.x * chunk_cells - n / 2.0) * cell, (key.y * chunk_cells - n / 2.0) * cell)
		_chunks.append({"mm": mm, "node": mmi, "rect": Rect2(origin, Vector2(size, size)), "count": items.size()})
		instance_count += items.size()


static func _load_rows(path: String) -> PackedStringArray:
	var rows := PackedStringArray()
	for line in FileAccess.get_file_as_string(path).split("\n"):
		var l := line.strip_edges(false, true)
		if l.is_empty() or l.begins_with("#"):
			continue
		rows.append(l)
	return rows


## Rumpun: `cards_per_clump` kartu mengelilingi pusat, tiap kartu condong ke luar (dari atas tetap
## terlihat berisi), 2 segmen tinggi agar angin & sibakan melengkungkan helai.
func _make_clump_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var lean := tan(deg_to_rad(card_lean_deg))
	for k in cards_per_clump:
		var a := TAU * k / cards_per_clump + 0.3
		var out := Vector3(cos(a), 0.0, sin(a))
		var right := Vector3(-sin(a), 0.0, cos(a))
		var up := (Vector3.UP + out * lean).normalized() * card_height
		var n := (out + Vector3.UP).normalized()
		var rows: Array = []
		for t: float in [0.0, 0.5, 1.0]:
			var p := out * card_offset + up * t
			rows.append([p - right * card_width * 0.5, p + right * card_width * 0.5, t])
		for i in 2:
			var lo: Array = rows[i]
			var hi: Array = rows[i + 1]
			var quad := [[lo[0], 0.0, lo[2]], [lo[1], 0.5, lo[2]], [hi[1], 0.5, hi[2]], [hi[0], 0.0, hi[2]]]
			for idx: int in [0, 1, 2, 0, 2, 3]:
				st.set_normal(n)
				st.set_color(Color.WHITE)
				st.set_uv(Vector2(quad[idx][1], quad[idx][2]))
				st.set_uv2(Vector2(float(k), 0.0))
				st.add_vertex(quad[idx][0])
	return st.commit()
