--!strict
-- FeelConfig - every client feel number: hit-stop and shake tiers, FOV punch, flashes, camera
-- modes, look sensitivity and input bindings. Copy to src/shared/Config/FeelConfig.luau.
-- Pure data (bindings are key NAMES, not Enum items), so tests/JuiceMath.spec.luau can require
-- it under Lune and pin the design. A feel pass is an edit here, never in a controller.
-- Numbers: hit-stop from roblox-animation/references/r6-force.md (jab 60-75 ms, finisher 120 ms);
-- trauma tiers and decay ported from gamedev-skills/awesome-gamedev-agent-skills (Apache-2.0),
-- game-feel.

return {
	-- Juice.Impact(tier). Trauma adds to the shake (0..1, shake = trauma^2); HitStop freezes the
	-- animation tracks of the models given; Fov punches the camera wider; Flash is one white pop.
	Tiers = {
		Light = { Trauma = 0.15, HitStop = 0, Fov = 0, Flash = false },
		Medium = { Trauma = 0.4, HitStop = 0.065, Fov = 0, Flash = false },
		Heavy = { Trauma = 0.8, HitStop = 0.12, Fov = 6, Flash = true },
	},
	HitStop = {
		-- Overlapping hits extend one freeze, but never past this long in a row.
		MaxChain = 0.2,
	},
	Shake = {
		TraumaDecayPerSecond = 1.2, -- full trauma settles in under a second
		Exponent = 2, -- shake = trauma ^ Exponent
		MaxPitch = 1.6, -- degrees at trauma 1
		MaxYaw = 1.6,
		MaxRoll = 2.5,
		Frequency = 30, -- noise time scale; higher = buzzier
	},
	FovPunch = { Attack = 0.04, Release = 0.25 },
	Flash = {
		MaxPerSecond = 3, -- WCAG 2.3.1: no more than three bright flashes a second
		Transparency = 0.55, -- start transparency of the white pop (1 = invisible)
		Seconds = 0.12,
	},
	Knockback = {
		MaxSpeed = 120, -- studs/s: the client refuses anything bigger, even from the server
		StunSeconds = 0.35, -- Running state stays disabled this long so the Humanoid cannot brake it
	},
	-- Player settings default (read from LocalPlayer attributes SettingShake / SettingReducedFlash /
	-- SettingReduceMotion; roblox-ui's settings page writes them, a DataStore restores them).
	Defaults = { Shake = 1, Flashes = true, ReduceMotion = false },

	Camera = {
		BaseFov = 70,
		Shoulder = { Right = 1.75, Up = 0.6, Back = 7, PivotHeight = 1.5, ProbeRadius = 0.4 },
		ZoomReturnRate = 8, -- after occlusion pulls the camera in, ease back out at this rate
		PitchMin = -70,
		PitchMax = 45,
		Recoil = { ReturnRate = 14, Epsilon = 0.001 },
		LockOn = {
			Tag = "LockOn", -- CollectionService tag on lockable models (players are added too)
			MaxAngle = 35, -- degrees from screen centre to be picked
			MaxDistance = 80,
			BreakDistance = 100,
			LoseSightSeconds = 1.0,
			TurnRate = 10, -- how fast the camera swings to face the target (1/s)
			Pitch = -12,
		},
	},

	Input = {
		BufferSeconds = 0.15, -- a press this recent still counts when the action becomes legal
		StickDeadzone = 0.2,
		Look = {
			MouseDegreesPerPixel = 0.25,
			TouchDegreesPerPixel = 0.35,
			StickDegreesPerSecond = 240,
			InvertY = false,
		},
		-- Keys: Enum.KeyCode or Enum.UserInputType names. Pad: Enum.KeyCode names.
		-- Touch: true puts an on-screen button for it when PreferredInput is Touch.
		Actions = {
			Attack = { Keys = { "MouseButton1" }, Pad = { "ButtonR2" }, Touch = true },
			Heavy = { Keys = { "R" }, Pad = { "ButtonY" }, Touch = true },
			Dodge = { Keys = { "Q" }, Pad = { "ButtonB" }, Touch = true },
			LockOn = { Keys = { "T" }, Pad = { "ButtonR3" }, Touch = true },
			Shoulder = { Keys = { "V" }, Pad = { "ButtonL3" }, Touch = false },
			Interact = { Keys = { "E" }, Pad = { "ButtonX" }, Touch = true },
		},
		TouchButton = { Size = 72, Gap = 10, Margin = 24 },
	},
}
