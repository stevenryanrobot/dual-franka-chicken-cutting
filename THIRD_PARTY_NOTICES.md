# Third-party model attribution

`assets/franka_emika_panda/` is copied from the Google DeepMind MuJoCo Menagerie repository:

https://github.com/google-deepmind/mujoco_menagerie/tree/main/franka_emika_panda

Pinned commit: `79a68d43c43bf2a2b281495be4c0fe7759506db2`.

The model's Apache-2.0 license and upstream README are retained in that directory. The source XML and meshes are vendored; the project constructs the two-arm scene in memory, renames entities, removes finger bodies and appends fixed tools. These scene-building changes are project code, not an upstream model release.

Python dependencies are installed separately and retain their own licenses. No proprietary chicken dataset, demonstration trajectory or NDA-covered data is included.
