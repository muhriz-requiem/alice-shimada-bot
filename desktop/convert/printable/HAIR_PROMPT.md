Read these files in full, in this order, before touching Blender:
1. D:\AliceShimadaBot\desktop\convert\printable\HAIR_SCOPE.md
2. D:\AliceShimadaBot\desktop\convert\printable\CLAUDE_BRIEF.md (background only)

Then rebuild the hair.

Blender is running with D:\AliceShimadaBot\assets\print\work\hair_work.blend open,
and the Blender MCP is connected (tools: mcp__blender__*). The scene holds `head`
and `torso` only, in millimetre units. Do not modify either of them; add the hair
as new object(s).

The constraints that matter, because they have already cost seven failed prints:
- no hair cards, ever - zero-thickness shells do not slice
- everything closed solids, joined and voxel-unioned ONCE at 0.45-0.5 mm
- nothing thinner than 1.5 mm in the body of a lock; free tips >= 0.6 mm
- bangs must stay out of the eye box: x +-10 mm, z 172..192 mm in front
- the headband must sit on the cap's OUTER surface, not inside it
- never use use_even_offset when solidifying a jagged rim

Work in small steps and keep every Blender call short (a few seconds). Do not
capture the viewport: the scene is ~250k tris and long calls stall the bridge.
Save D:\AliceShimadaBot\assets\print\work\hair.blend after each successful step.

When finished, export D:\AliceShimadaBot\assets\print\v36\hair.stl (create the
folder) and report: bounding box, triangle count, smallest tip you kept, and how
many separate solids you started from.

Do not slice or export the figure. Do not start other tasks.
