# SPDX-License-Identifier: MIT-0
# Godot 4 · GDScript
#
# Autoload   Score.gd as Score
# Editor     Set SCORE_API_KEY before opening Godot.
# Export     Put the key alone in res://score.key. Include score.key
#            in the non-resource export filter.
# Web        Supported with a reachable HTTPS API.
#
# Use a development key for tests. Keep score.key out of Git and assume
# anyone with an exported build can read the key.

extends Node
## Await each call and check [code]result.has("error")[/code] before using the reply.
## Requests retry once on network or server errors. On HTTP 429,
## [code]result.error.retry_after[/code] gives the Retry-After delay in seconds.

const API_BASE := "@API_BASE@"

## Overrides SCORE_API_KEY and score.key when set at runtime.
var api_key := ""


## Looks up a name without recording play. Use 3–32 ASCII letters or digits.
## Returns the uppercase name, [code]played_this_game[/code] and current scores.
func player(arcade_name: String) -> Dictionary:
	return await _request("/player?name=" + arcade_name.uri_encode())


## Records a visit before the player scores. The first result does this automatically.
func confirm(arcade_name: String) -> Dictionary:
	return await _request("/player/confirm", {"name": arcade_name})


## Saves the highest whole percentage (0–100) for the jam total.
## At 75% completion, call [code]await Score.progress(arcade_name, 75)[/code].
func progress(arcade_name: String, percent: int) -> Dictionary:
	return await _request("/progress", {"name": arcade_name, "progress": percent})


## Returns the personal best after submitting [param value] (±9007199254740991).
## Use whole points or counts, milliseconds for time, centimetres for distance,
## and hundredths for percentage or currency.
func highscore(arcade_name: String, value: int) -> Dictionary:
	return await _request("/highscore", {"name": arcade_name, "value": value})


## Unlocks an achievement once per player. Define the ID in the dashboard
## before calling [code]await Score.unlock(arcade_name, "first_win")[/code].
func unlock(arcade_name: String, achievement: String) -> Dictionary:
	return await _request("/achievement", {"name": arcade_name, "achievement": achievement})


## Lists this game's achievement IDs, names and descriptions.
func achievements() -> Dictionary:
	return await _request("/achievements")


## Gets ranked personal bests. Skip [param offset] entries and request 1–100 per page.
func leaderboard(limit: int = 25, offset: int = 0) -> Dictionary:
	return await _request("/leaderboard?limit=%d&offset=%d" % [limit, offset])


func _timeout(http: HTTPRequest) -> void:
	# cancel_request() stops the transfer without waking the awaiting caller.
	http.cancel_request()
	http.request_completed.emit(HTTPRequest.RESULT_TIMEOUT, 0, PackedStringArray(), PackedByteArray())


func _request(path: String, data: Dictionary = {}) -> Dictionary:
	var key := api_key.strip_edges()
	if key.is_empty():
		key = OS.get_environment("SCORE_API_KEY").strip_edges()
	if key.is_empty() and FileAccess.file_exists("res://score.key"):
		key = FileAccess.get_file_as_string("res://score.key").strip_edges()
	if key.is_empty() or "\n" in key or "\r" in key:
		return {"error": {"code": "invalid_key", "message": "Configure a Score key."}}
	var headers := PackedStringArray(["X-API-Key: " + key])
	var method := HTTPClient.METHOD_GET
	var body := ""
	if not data.is_empty():
		headers.append("Content-Type: application/json")
		method = HTTPClient.METHOD_POST
		body = JSON.stringify(data)

	for attempt in range(2):
		var http := HTTPRequest.new()
		http.process_mode = Node.PROCESS_MODE_ALWAYS
		http.max_redirects = 0
		add_child(http)
		var response: Array = []
		if http.request(API_BASE + path, headers, method, body) == OK:
			# Before Godot 4.6 the built-in HTTP timeout follows Engine.time_scale.
			var deadline := get_tree().create_timer(5.0, true, false, true)
			var expire := _timeout.bind(http)
			deadline.timeout.connect(expire)
			response = await http.request_completed
			deadline.timeout.disconnect(expire)
		http.queue_free()
		if not response.is_empty() and response[0] == HTTPRequest.RESULT_SUCCESS:
			var status: int = response[1]
			var result = JSON.parse_string(response[3].get_string_from_utf8())
			if status == 200 and result is Dictionary and (
				not path.begins_with("/player")
				or (result.get("name") is String and result.get("played_this_game") is bool)
			):
				return result
			if status < 500 or attempt == 1:
				if not result is Dictionary or not result.get("error") is Dictionary:
					result = {"error": {"code": "invalid_response", "message": "Unexpected Score response."}}
				result.error.status = status
				for header in response[2]:
					if header.to_lower().begins_with("retry-after:"):
						result.error.retry_after = header.get_slice(":", 1).strip_edges().to_int()
				return result
		if attempt == 0:
			await get_tree().create_timer(0.5, true, false, true).timeout
	return {"error": {"code": "network_error", "message": "Score is unreachable."}}


# Optional name prompt for a menu script
#
# On submit, show the result of await join_game(text, played_before).
# Call again for a different name. Set share only with the player's consent.
# Cancel closes the prompt without submitting.
#
# func join_game(text: String, played_before: bool, share := false) -> String:
# 	var player := await Score.player(text)
# 	if player.has("error"):
# 		return player.error.message
# 	if player.played_this_game and not played_before and not share:
# 		return "Choose a different name or share the existing results."
# 	var result := await Score.confirm(player.name)
# 	if result.has("error"):
# 		return result.error.message
# 	return "Playing as " + result.name
