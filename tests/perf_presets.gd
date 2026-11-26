extends SceneTree
## Ukur FPS tiap preset grafis x mode kamera (butuh jendela, vsync dimatikan):
##   ./dev.sh perf
func _initialize() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	var w := (load("res://scenes/world/Kampung.tscn") as PackedScene).instantiate()
	root.add_child(w)
	for k in 10: await process_frame
	var cam := w.get_node("IsoCamera") as IsoCamera
	var light := w.get_node("DayLighting") as DayLighting
	for m in [IsoCamera.Mode.ISO, IsoCamera.Mode.THIRD_PERSON]:
		cam.set_mode(m)
		for q in [DayLighting.Quality.RENDAH, DayLighting.Quality.SEDANG, DayLighting.Quality.TINGGI]:
			DayLighting.quality = q
			light.apply()
			for k in 120: await process_frame
			print("%s %-7s fps %d" % ["ISO" if m == 0 else "TPS", DayLighting.QUALITY_NAMES[q], Engine.get_frames_per_second()])
	DayLighting.quality = DayLighting.Quality.SEDANG
	quit()
