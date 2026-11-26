class_name Interactable
extends Area3D
## Titik interaksi (mis. depan pintu bangunan). Memancarkan sinyal saat Player masuk/keluar.

signal player_entered(area: Interactable)
signal player_exited(area: Interactable)

const LAYER_INTERACTABLE := 1 << 3
const LAYER_PLAYER := 1 << 1

@export var target_id: String = ""
@export var label: String = ""
## Scene tujuan jika bisa dimasuki (kosong = hanya info).
@export_file("*.tscn") var interior: String = ""
@export var radius: float = 1.3


func _ready() -> void:
	collision_layer = LAYER_INTERACTABLE
	collision_mask = LAYER_PLAYER
	monitorable = false
	var shape := CollisionShape3D.new()
	var sphere := SphereShape3D.new()
	sphere.radius = radius
	shape.shape = sphere
	shape.position.y = 0.8
	add_child(shape)
	body_entered.connect(func(b: Node3D) -> void:
		if b is Player:
			player_entered.emit(self))
	body_exited.connect(func(b: Node3D) -> void:
		if b is Player:
			player_exited.emit(self))


func can_enter() -> bool:
	return interior != ""
