extends SceneTree

func _initialize() -> void:
	for type_name in ["SpriteBase3D", "BaseMaterial3D", "Camera3D", "WorldEnvironment"]:
		print("--- ", type_name)
		for prop in ClassDB.class_get_property_list(type_name, true):
			var prop_name = str(prop.get("name", ""))
			if prop_name.contains("alpha") or prop_name.contains("billboard") or prop_name.contains("filter") or prop_name.contains("shadow") or prop_name.contains("pixel") or prop_name.contains("shaded") or prop_name.contains("double") or prop_name.contains("dof") or prop_name.contains("environment") or prop_name.contains("attributes") or prop_name.contains("keep") or prop_name.contains("fov") or prop_name.contains("projection") or prop_name.contains("cull") or prop_name.contains("transparen"):
				print("  ", prop_name)
	quit(0)
