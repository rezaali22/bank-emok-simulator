class_name DayLighting
extends Node3D
## Pencahayaan siang bersama (environment + matahari) + preset kualitas grafis.
## F9 (aksi "graphics_quality") berganti Rendah → Sedang → Tinggi. Preset bertahan antar scene.
##
## Ukuran FPS (Intel UHD, 1280x720, peta kampung; ukur ulang: ./dev.sh perf):
##   Isometrik:    Rendah ±53 · Sedang ±55 · Tinggi ±37
##   Orang ketiga: Rendah ±105 · Sedang ±80 · Tinggi ±38

enum Quality { RENDAH, SEDANG, TINGGI }
const QUALITY_NAMES: Array[String] = ["Rendah", "Sedang", "Tinggi"]

static var quality: Quality = Quality.SEDANG

## Arah matahari (derajat, X = elevasi negatif, Y = azimut). Default: dari barat-barat daya, 52° di atas
## horizon, sehingga bayangan jatuh ke kanan-bawah layar kamera isometrik (terlihat, tidak tertutup objek).
## Diatur lewat properti (bukan Transform3D di .tscn) agar tidak salah urutan baris/kolom matriks.
@export var sun_rotation_deg: Vector3 = Vector3(-52.0, -72.0, 0.0)

@onready var world_environment: WorldEnvironment = $WorldEnvironment
@onready var sun: DirectionalLight3D = $Sun

var _label: Label


func _ready() -> void:
	sun.rotation_degrees = sun_rotation_deg
	apply()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed(&"graphics_quality"):
		quality = ((quality + 1) % 3) as Quality
		apply()
		_show_label("Grafik: %s" % QUALITY_NAMES[quality])


func apply() -> void:
	var env := world_environment.environment
	var shadow_size := 4096
	# Filter soft shadow memutar sampel PCF secara acak per piksel -> tepi bayangan berbintik bila sampel
	# sedikit. ULTRA + blur sedang = mulus. Jangan pakai TAA untuk ini: daun, bunga & rumput digoyang angin
	# di shader (TIME) tanpa motion vector, sehingga TAA membuat jejak/bayangan ganda saat bergerak.
	var shadow_filter := RenderingServer.SHADOW_QUALITY_SOFT_ULTRA
	var shadow_blur := 0.7
	var ssao_quality := RenderingServer.ENV_SSAO_QUALITY_MEDIUM
	match quality:
		Quality.RENDAH:
			shadow_size = 2048
			shadow_filter = RenderingServer.SHADOW_QUALITY_SOFT_VERY_LOW
			shadow_blur = 0.8
			env.ssao_enabled = false
			env.ssil_enabled = false
			env.ssr_enabled = false
			sun.light_angular_distance = 0.0
		Quality.SEDANG:
			env.ssao_enabled = true
			env.ssil_enabled = false
			env.ssr_enabled = true
			sun.light_angular_distance = 0.0
		Quality.TINGGI:
			shadow_size = 8192
			ssao_quality = RenderingServer.ENV_SSAO_QUALITY_HIGH
			env.ssao_enabled = true
			env.ssil_enabled = true
			env.ssr_enabled = true
			sun.light_angular_distance = 0.6   # bayangan lembut (PCSS)
	sun.shadow_blur = shadow_blur
	RenderingServer.directional_shadow_atlas_set_size(shadow_size, true)
	RenderingServer.directional_soft_shadow_filter_set_quality(shadow_filter)
	RenderingServer.positional_soft_shadow_filter_set_quality(shadow_filter)  # lampu omni/spot (interior)
	RenderingServer.environment_set_ssao_quality(ssao_quality, true, 0.5, 2, 50.0, 300.0)
	get_tree().call_group(&"grass_field", &"set_quality", quality)
	get_tree().call_group(&"iso_camera", &"refresh_environment")


func _show_label(text: String) -> void:
	if _label == null:
		var layer := CanvasLayer.new()
		layer.layer = 50
		add_child(layer)
		_label = Label.new()
		_label.position = Vector2(24, 56)
		_label.add_theme_font_size_override(&"font_size", 22)
		_label.add_theme_constant_override(&"outline_size", 6)
		_label.add_theme_color_override(&"font_outline_color", Color(0, 0, 0, 0.8))
		layer.add_child(_label)
	_label.text = text
	_label.show()
	get_tree().create_timer(2.0).timeout.connect(_label.hide)
