extends Node3D
## Open world kampung: baca layout peta (hasil build Blender), pasang titik interaksi
## di depan pintu tiap bangunan, atur spawn pemain.

@export_file("*.json") var layout_path: String = "res://data/maps/kampung_sukamaju.json"

var layout: Dictionary = {}
var _buildings: Dictionary = {}       # id -> Dictionary
var _nearby: Array[Interactable] = []

@onready var player: Player = $Player
@onready var iso_camera: IsoCamera = $IsoCamera
@onready var prompt: Label = $HUD/Prompt
@onready var toast: Label = $HUD/Toast
@onready var location_label: Label = $HUD/Location


func _ready() -> void:
	layout = load_layout(layout_path)
	location_label.text = String(layout.get("name", "")).to_upper()
	for b: Dictionary in layout.get("buildings", []):
		_buildings[b["id"]] = b
		_add_interactable(b)
	_spawn_motors(layout.get("motors", []))
	_spawn_cars(layout.get("cars", []))
	_place_player(SceneRouter.take_spawn())
	iso_camera.snap()
	prompt.hide()
	toast.hide()


static func load_layout(path: String) -> Dictionary:
	var text := FileAccess.get_file_as_string(path)
	var data: Variant = JSON.parse_string(text)
	if data is Dictionary:
		return data
	push_error("Layout peta tidak valid: %s" % path)
	return {}


static func to_vec3(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])


func _add_interactable(b: Dictionary) -> void:
	if b["type"] in ["gapura", "lapangan"]:
		return
	var area := Interactable.new()
	area.name = "Pintu_%s" % b["id"]
	area.target_id = b["id"]
	area.label = b["name"]
	area.interior = b.get("interior", "")
	area.position = to_vec3(b["door"])
	add_child(area)
	area.player_entered.connect(_on_player_entered)
	area.player_exited.connect(_on_player_exited)


## Motor parkir di teras rumah & kantor (collision-nya sudah ada di mesh peta).
func _spawn_motors(list: Array) -> void:
	var root := Node3D.new()
	root.name = "Motor"
	add_child(root)
	for m: Dictionary in list:
		var node := Motor.spawn(m)
		if node != null:
			root.add_child(node)


## Mobil parkir di lahan parkir (collision-nya sudah ada di mesh peta).
func _spawn_cars(list: Array) -> void:
	var root := Node3D.new()
	root.name = "Mobil"
	add_child(root)
	for m: Dictionary in list:
		var node := Mobil.spawn(m)
		if node != null:
			root.add_child(node)


func _place_player(spawn_id: String) -> void:
	var pos: Vector3
	var yaw: float
	if spawn_id != "" and _buildings.has(spawn_id):
		var b: Dictionary = _buildings[spawn_id]
		yaw = float(b["facing_yaw"]) + PI          # keluar pintu: membelakangi bangunan
		pos = to_vec3(b["door"]) + Vector3(sin(yaw), 0.0, cos(yaw)) * 0.6
	else:
		var spawn: Dictionary = layout.get("spawn", {})
		pos = to_vec3(spawn.get("position", [0, 0, 0]))
		yaw = float(spawn.get("yaw", 0.0))
	player.teleport(pos + Vector3.UP * 0.05)
	player.rotation.y = yaw
	player.respawn_position = player.global_position


func _on_player_entered(area: Interactable) -> void:
	_nearby.append(area)
	_update_prompt()


func _on_player_exited(area: Interactable) -> void:
	_nearby.erase(area)
	_update_prompt()


func _current() -> Interactable:
	return _nearby.back() if not _nearby.is_empty() else null


func _update_prompt() -> void:
	var a := _current()
	if a == null:
		prompt.hide()
		return
	prompt.text = ("[F] Masuk — %s" % a.label) if a.can_enter() else a.label
	prompt.show()


func _unhandled_input(event: InputEvent) -> void:
	if not event.is_action_pressed(&"interact"):
		return
	var a := _current()
	if a == null:
		return
	if a.can_enter():
		SceneRouter.goto(get_tree(), a.interior, a.target_id)
	else:
		_show_toast("%s — belum ada aksi (segera hadir)" % a.label)


func _show_toast(msg: String) -> void:
	toast.text = msg
	toast.show()
	get_tree().create_timer(2.5).timeout.connect(toast.hide)
