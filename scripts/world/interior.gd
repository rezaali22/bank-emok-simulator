extends Node3D
## Scene interior: pemain muncul di dekat pintu, keluar lewat ExitArea kembali ke peta.

@export_file("*.tscn") var exit_scene: String = SceneRouter.KAMPUNG
## ID bangunan di layout peta (pemain muncul di depan pintunya saat keluar).
@export var exit_spawn_id: String = "RumahKetua"
@export var entry_position: Vector3 = Vector3(-2.3, 0.05, 1.2)
@export var entry_yaw_deg: float = 90.0

@onready var player: Player = $Player
@onready var iso_camera: IsoCamera = $IsoCamera
@onready var exit_area: Area3D = $ExitArea


func _ready() -> void:
	SceneRouter.take_spawn()
	player.global_position = entry_position
	player.rotation.y = deg_to_rad(entry_yaw_deg)
	player.respawn_position = entry_position
	iso_camera.snap()
	# aktifkan pintu keluar setelah pemain sudah di posisi masuk
	await get_tree().physics_frame
	exit_area.body_entered.connect(_on_exit_body_entered)


func _on_exit_body_entered(body: Node3D) -> void:
	if body is Player:
		SceneRouter.goto(get_tree(), exit_scene, exit_spawn_id)
