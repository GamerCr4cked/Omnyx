extends SceneTree

## Offline visual spike for the 2.5D direction.
## Renders the road map as a 3D diorama with billboard actors and saves
## _shot_hd2d.png. Run with:
##   godot --path . --rendering-driver opengl3 --script res://tests/hd2d_prototype.gd

const MAP_ID := "road"
const ATLAS := "res://assets/default_atlas/atlas.png"
const ATLAS_DATA := "res://assets/default_atlas/atlas.json"
const OUTPUT := "res://_shot_hd2d.png"
const TILE := 1.0

var world: OmnyxWorld
var game_map: OmnyxMap
var scene: Node3D
var tiles: Dictionary = {}
var atlas_columns := 8
var atlas_tile := 32


func _initialize() -> void:
	_run()


func _run() -> void:
	world = load("res://src/data/WorldData.gd").open("res://worlds/exile/world.json")
	game_map = world.load_map(MAP_ID)
	var atlas_data := world.read_json(ATLAS_DATA)
	tiles = atlas_data.get("tiles", {})
	atlas_columns = maxi(1, int(atlas_data.get("columns", 8)))
	atlas_tile = maxi(1, int(atlas_data.get("tile", 32)))

	var viewport := SubViewport.new()
	viewport.size = Vector2i(1280, 720)
	viewport.own_world_3d = true
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	viewport.msaa_3d = Viewport.MSAA_4X
	root.add_child(viewport)

	scene = Node3D.new()
	viewport.add_child(scene)
	_build_environment()
	_build_ground()
	_build_forest()
	_build_props()
	_build_actors()
	_build_camera()
	_build_grade(viewport)

	await _frames(30)
	await RenderingServer.frame_post_draw
	var image := viewport.get_texture().get_image()
	image.save_png(OUTPUT)
	print("wrote ", OUTPUT, " ", image.get_size())
	quit(0)


func _build_environment() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("0c1718")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("a9c3c9")
	env.ambient_light_energy = 0.42
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.tonemap_exposure = 1.15
	env.glow_enabled = true
	env.glow_intensity = 0.55
	env.glow_bloom = 0.12
	env.glow_hdr_threshold = 1.0
	env.fog_enabled = true
	env.fog_light_color = Color("2b453c")
	env.fog_light_energy = 0.55
	env.fog_density = 0.012
	env.fog_aerial_perspective = 0.35
	env.adjustment_enabled = true
	env.adjustment_contrast = 1.08
	env.adjustment_saturation = 1.14

	var world_env := WorldEnvironment.new()
	world_env.environment = env
	scene.add_child(world_env)

	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-52, -38, 0)
	sun.light_color = Color("ffe0b6")
	sun.light_energy = 1.55
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 48.0
	sun.directional_shadow_blend_splits = true
	scene.add_child(sun)

	var fill := OmniLight3D.new()
	fill.position = Vector3(16, 4.5, 15)
	fill.omni_range = 18.0
	fill.light_energy = 0.55
	fill.light_color = Color("cfe3d1")
	fill.shadow_enabled = false
	scene.add_child(fill)


func _build_ground() -> void:
	var atlas_texture := load(ATLAS) as Texture2D
	var material := StandardMaterial3D.new()
	material.albedo_texture = atlas_texture
	material.vertex_color_use_as_albedo = true
	material.roughness = 0.96
	material.metallic = 0.0
	material.specular_mode = BaseMaterial3D.SPECULAR_DISABLED
	material.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS
	material.cull_mode = BaseMaterial3D.CULL_DISABLED

	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for ty in range(game_map.height):
		for tx in range(game_map.width):
			var index := ty * game_map.width + tx
			if index >= game_map.ground.size():
				continue
			var value := int(game_map.ground[index])
			var tile_name := _palette_name(value)
			var uv := _uv_rect(tile_name)
			if uv.size == Vector2.ZERO:
				continue
			var tint := _tile_tint(tx, ty, tile_name)
			var x0 := float(tx)
			var x1 := x0 + TILE
			var z0 := float(ty)
			var z1 := z0 + TILE
			_quad(st, x0, z0, x1, z1, uv, tint, 0.0)
			var decor := game_map.decor_value(tx, ty)
			var decor_name := _palette_name(decor)
			if decor_name != "" and decor_name != "tree" and decor_name != "bramble":
				var decor_uv := _uv_rect(decor_name)
				if decor_uv.size != Vector2.ZERO:
					_quad(st, x0, z0, x1, z1, decor_uv, Color.WHITE, 0.015)

	var mesh_instance := MeshInstance3D.new()
	mesh_instance.name = "Ground"
	mesh_instance.mesh = st.commit()
	mesh_instance.material_override = material
	mesh_instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	scene.add_child(mesh_instance)

	var far_ground := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(220, 220)
	var far_mat := StandardMaterial3D.new()
	far_mat.albedo_color = Color("12241b")
	far_mat.roughness = 1.0
	far_mat.specular_mode = BaseMaterial3D.SPECULAR_DISABLED
	far_ground.mesh = plane
	far_ground.material_override = far_mat
	far_ground.position = Vector3(game_map.width * 0.5, -0.06, game_map.height * 0.5)
	scene.add_child(far_ground)


func _quad(st: SurfaceTool, x0: float, z0: float, x1: float, z1: float, uv: Rect2, tint: Color, lift: float) -> void:
	var y := lift
	var normal := Vector3.UP
	var corners := [
		[Vector3(x0, y, z0), Vector2(uv.position.x, uv.position.y)],
		[Vector3(x1, y, z0), Vector2(uv.end.x, uv.position.y)],
		[Vector3(x1, y, z1), Vector2(uv.end.x, uv.end.y)],
		[Vector3(x0, y, z1), Vector2(uv.position.x, uv.end.y)],
	]
	for index in [0, 1, 2, 0, 2, 3]:
		var corner: Array = corners[index]
		st.set_normal(normal)
		st.set_uv(corner[1])
		st.set_color(tint)
		st.add_vertex(corner[0])


func _build_forest() -> void:
	var trunks: Array[Transform3D] = []
	var trunk_colours: Array[Color] = []
	var canopies: Array[Transform3D] = []
	var canopy_colours: Array[Color] = []
	var tree_count := 0
	for ty in range(game_map.height):
		for tx in range(game_map.width):
			if _palette_name(game_map.decor_value(tx, ty)) != "tree":
				continue
			tree_count += 1
			var rng := RandomNumberGenerator.new()
			rng.seed = hash(Vector2i(tx, ty))
			var px := tx + 0.5 + rng.randf_range(-0.12, 0.12)
			var pz := ty + 0.5 + rng.randf_range(-0.12, 0.12)
			var height := rng.randf_range(1.1, 1.55)
			var width := rng.randf_range(0.10, 0.16)
			trunks.append(Transform3D(
				Basis().scaled(Vector3(width, height, width)),
				Vector3(px, height * 0.5, pz)
			))
			trunk_colours.append(Color("4b3728").lightened(rng.randf_range(-0.05, 0.08)))

			var scale := rng.randf_range(1.35, 1.85)
			canopies.append(Transform3D(
				Basis().scaled(Vector3(scale, scale * 0.82, scale)),
				Vector3(px, height + scale * 0.32, pz)
			))
			var leaf := Color("2f5d37").lerp(Color("6f8f45"), rng.randf_range(0.0, 0.65))
			canopy_colours.append(leaf)
			var puff := scale * rng.randf_range(0.55, 0.75)
			canopies.append(Transform3D(
				Basis().scaled(Vector3(puff, puff * 0.9, puff)),
				Vector3(px + rng.randf_range(-0.3, 0.3), height + scale * 0.72, pz + rng.randf_range(-0.25, 0.25))
			))
			canopy_colours.append(leaf.lightened(rng.randf_range(0.0, 0.12)))

	var trunk_mesh := CylinderMesh.new()
	trunk_mesh.top_radius = 0.5
	trunk_mesh.bottom_radius = 0.7
	trunk_mesh.height = 1.0
	trunk_mesh.radial_segments = 6
	trunk_mesh.rings = 2
	var trunk_material := StandardMaterial3D.new()
	trunk_material.albedo_color = Color.WHITE
	trunk_material.vertex_color_use_as_albedo = true
	trunk_material.roughness = 0.95
	trunk_material.specular_mode = BaseMaterial3D.SPECULAR_DISABLED
	trunk_material.cull_mode = BaseMaterial3D.CULL_DISABLED
	_add_multimesh(trunk_mesh, trunk_material, trunks, trunk_colours)

	var canopy_mesh := SphereMesh.new()
	canopy_mesh.radius = 0.5
	canopy_mesh.height = 1.0
	canopy_mesh.radial_segments = 7
	canopy_mesh.rings = 4
	var canopy_material := StandardMaterial3D.new()
	canopy_material.albedo_color = Color.WHITE
	canopy_material.vertex_color_use_as_albedo = true
	canopy_material.roughness = 0.92
	canopy_material.specular_mode = BaseMaterial3D.SPECULAR_DISABLED
	canopy_material.cull_mode = BaseMaterial3D.CULL_DISABLED
	_add_multimesh(canopy_mesh, canopy_material, canopies, canopy_colours)
	print("trees: ", tree_count)


func _build_props() -> void:
	var brambles: Array[Transform3D] = []
	var bramble_colours: Array[Color] = []
	var berries: Array[Transform3D] = []
	var berry_colours: Array[Color] = []
	for ty in range(game_map.height):
		for tx in range(game_map.width):
			if _palette_name(game_map.decor_value(tx, ty)) != "bramble":
				continue
			var rng := RandomNumberGenerator.new()
			rng.seed = hash(Vector2i(tx, ty)) + 77
			for index in range(3):
				var scale := rng.randf_range(0.55, 0.85)
				brambles.append(Transform3D(
					Basis().scaled(Vector3(scale, scale * 0.8, scale)),
					Vector3(tx + 0.5 + rng.randf_range(-0.28, 0.28), 0.35, ty + 0.5 + rng.randf_range(-0.28, 0.28))
				))
				bramble_colours.append(Color("16251a").lightened(rng.randf_range(0.0, 0.08)))
			for index in range(4):
				berries.append(Transform3D(
					Basis().scaled(Vector3(0.09, 0.09, 0.09)),
					Vector3(tx + 0.5 + rng.randf_range(-0.35, 0.35), rng.randf_range(0.35, 0.7), ty + 0.5 + rng.randf_range(-0.35, 0.35))
				))
				berry_colours.append(Color("b4434f"))

	if not brambles.is_empty():
		var mesh := SphereMesh.new()
		mesh.radius = 0.5
		mesh.height = 1.0
		mesh.radial_segments = 6
		mesh.rings = 3
		var material := StandardMaterial3D.new()
		material.albedo_color = Color.WHITE
		material.vertex_color_use_as_albedo = true
		material.roughness = 0.9
		material.specular_mode = BaseMaterial3D.SPECULAR_DISABLED
		material.cull_mode = BaseMaterial3D.CULL_DISABLED
		_add_multimesh(mesh, material, brambles, bramble_colours)
		var berry_material := StandardMaterial3D.new()
		berry_material.albedo_color = Color.WHITE
		berry_material.vertex_color_use_as_albedo = true
		berry_material.emission_enabled = true
		berry_material.emission = Color("6d1f2a")
		berry_material.emission_energy_multiplier = 0.6
		_add_multimesh(mesh, berry_material, berries, berry_colours)


func _build_actors() -> void:
	_add_actor("res://assets/default_atlas/ren.png", Vector3(12.4, 0, 10.7), 0, 0.055, "Ren")
	_add_actor("res://assets/default_atlas/fen.png", Vector3(10.5, 0, 10.9), 6, 0.055, "Fen")
	_add_actor("res://assets/default_atlas/wolf.png", Vector3(15.3, 0, 10.4), 3, 0.05, "Wolf")


func _add_actor(path: String, at: Vector3, frame: int, pixel: float, label: String) -> void:
	var sprite := Sprite3D.new()
	sprite.name = label
	sprite.texture = load(path)
	sprite.hframes = 3
	sprite.vframes = 4
	sprite.frame = frame
	sprite.pixel_size = pixel
	sprite.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	sprite.shaded = true
	sprite.double_sided = true
	sprite.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
	sprite.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	sprite.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	sprite.modulate = Color(1.06, 1.02, 0.96)
	sprite.position = at + Vector3(0, 0.055 * 16.0, 0)
	scene.add_child(sprite)

	var shadow := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.orientation = PlaneMesh.FACE_Y
	plane.size = Vector2(1.15, 0.75)
	var material := StandardMaterial3D.new()
	material.albedo_texture = _soft_shadow_texture()
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.cull_mode = BaseMaterial3D.CULL_DISABLED
	material.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	material.no_depth_test = true
	material.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR
	shadow.mesh = plane
	shadow.material_override = material
	shadow.position = at + Vector3(0, 0.025, 0)
	shadow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	scene.add_child(shadow)


func _build_camera() -> void:
	var camera := Camera3D.new()
	camera.name = "Camera"
	camera.fov = 42.0
	camera.near = 0.1
	camera.far = 120.0
	scene.add_child(camera)
	camera.look_at_from_position(Vector3(16.5, 11.0, 24.0), Vector3(16.5, 1.2, 10.0), Vector3.UP)
	camera.current = true


func _build_grade(viewport: SubViewport) -> void:
	var layer := CanvasLayer.new()
	layer.layer = 2
	viewport.add_child(layer)

	var grade := ColorRect.new()
	grade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	grade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var shader := Shader.new()
	shader.code = """
shader_type canvas_item;

uniform sampler2D screen_tex : hint_screen_texture, repeat_disable, filter_linear;
uniform float focus_y = 0.54;
uniform float blur_amount = 0.0032;
uniform float vignette_strength : hint_range(0.0, 1.5) = 0.55;

vec3 sample_shift(vec2 uv, float radius) {
	vec3 sum = vec3(0.0);
	int taps = 0;
	for (int x = -2; x <= 2; x++) {
		for (int y = -2; y <= 2; y++) {
			vec2 offset = vec2(float(x), float(y)) * radius;
			sum += texture(screen_tex, uv + offset).rgb;
			taps++;
		}
	}
	return sum / float(taps);
}

void fragment() {
	vec2 uv = SCREEN_UV;
	float distance_from_focus = abs(uv.y - focus_y);
	float depth_blur = smoothstep(0.16, 0.52, distance_from_focus) * blur_amount;
	vec3 base = texture(screen_tex, uv).rgb;
	vec3 blurred = sample_shift(uv, depth_blur);
	vec3 colour = mix(base, blurred, smoothstep(0.14, 0.38, distance_from_focus));
	float aberration = 0.0009 * smoothstep(0.2, 0.7, distance_from_focus);
	colour.r = mix(colour.r, texture(screen_tex, uv + vec2(aberration, 0.0)).r, 0.35);
	colour.b = mix(colour.b, texture(screen_tex, uv - vec2(aberration, 0.0)).b, 0.35);
	float vignette = smoothstep(1.0, 0.28, length((uv - 0.5) * vec2(1.0, 0.82)));
	colour *= mix(1.0 - vignette_strength * 0.45, 1.0, vignette);
	float grain = fract(sin(dot(uv * vec2(1280.0, 720.0) + TIME * 37.0, vec2(12.9898, 78.233))) * 43758.5453);
	colour += (grain - 0.5) * 0.018;
	colour = pow(colour, vec3(1.02, 1.0, 1.04));
	COLOR = vec4(colour, 1.0);
}
"""
	var material := ShaderMaterial.new()
	material.shader = shader
	grade.material = material
	layer.add_child(grade)


func _soft_shadow_texture() -> Texture2D:
	var gradient := Gradient.new()
	gradient.colors = PackedColorArray([
		Color(0.03, 0.04, 0.03, 0.48),
		Color(0.03, 0.04, 0.03, 0.0),
	])
	gradient.offsets = PackedFloat32Array([0.0, 1.0])
	var texture := GradientTexture2D.new()
	texture.gradient = gradient
	texture.width = 64
	texture.height = 64
	texture.fill = GradientTexture2D.FILL_RADIAL
	texture.fill_from = Vector2(0.5, 0.5)
	texture.fill_to = Vector2(1.0, 0.5)
	return texture


func _add_multimesh(mesh: Mesh, material: Material, transforms: Array, colours: Array) -> void:
	if transforms.is_empty():
		return
	var multimesh := MultiMesh.new()
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.use_colors = true
	multimesh.mesh = mesh
	multimesh.instance_count = transforms.size()
	for index in range(transforms.size()):
		multimesh.set_instance_transform(index, transforms[index])
		multimesh.set_instance_color(index, colours[index])
	var instance := MultiMeshInstance3D.new()
	instance.multimesh = multimesh
	instance.material_override = material
	instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	scene.add_child(instance)


func _palette_name(value: int) -> String:
	if value < 0 or value >= game_map.palette.size():
		return ""
	return str(game_map.palette[value])


func _uv_rect(tile_name: String) -> Rect2:
	if not tiles.has(tile_name):
		return Rect2()
	var index := int(tiles[tile_name])
	var texture_size := float(atlas_tile * atlas_columns)
	var rows := maxi(1, int(load(ATLAS).get_height() / atlas_tile))
	var col := index % atlas_columns
	var row := index / atlas_columns
	if row >= rows:
		return Rect2()
	var inset := 0.35 / texture_size
	var u0 := float(col * atlas_tile) / texture_size + inset
	var v0 := float(row * atlas_tile) / float(atlas_tile * rows) + inset
	var u1 := float((col + 1) * atlas_tile) / texture_size - inset
	var v1 := float((row + 1) * atlas_tile) / float(atlas_tile * rows) - inset
	return Rect2(u0, v0, u1 - u0, v1 - v0)


func _tile_tint(tx: int, ty: int, tile_name: String) -> Color:
	var h := hash(Vector2i(tx, ty))
	var n := float(h & 255) / 255.0
	var m := float((h >> 8) & 255) / 255.0
	if tile_name == "path":
		return Color(0.92 + 0.10 * n, 0.88 + 0.10 * m, 0.80 + 0.08 * n)
	return Color(0.88 + 0.16 * n, 0.90 + 0.12 * m, 0.86 + 0.14 * n)


func _frames(count: int) -> void:
	for _index in range(count):
		await process_frame
