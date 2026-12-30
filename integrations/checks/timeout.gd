extends SceneTree


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var score := preload("res://Score.gd").new()
	root.add_child(score)
	score.api_key = "test-key"
	paused = true
	Engine.time_scale = 0.0
	var start := Time.get_ticks_msec()
	var result := await score.player("Alex")
	if result.get("error", {}).get("code") != "network_error" or Time.get_ticks_msec() - start < 9500:
		push_error("Expected a timeout and retry while the game clock was stopped")
		quit(1)
		return
	print("Godot GDScript timeout and retry passed")
	quit()
