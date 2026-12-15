# Title version note

A tiny NookKit patch, made as an example for the Project Dodo Mod Store. It changes one text: the version line in the
corner of the title screen now reads "Project Dodo · 3.0.3". Nothing else in the game changes, and turning the mod off
in the launcher brings the original text back.

How it works: `NookKit/Message/version.json` names the message file (`Version`, in the `LayoutMsg` archive), the
message's label (`0001`) and the new text, per language. `default` is used for every language that isn't listed.
