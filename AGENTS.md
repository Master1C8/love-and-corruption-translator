# Love and Corruption runtime translation

Use the owner's configured launcher profile for real-time translation and translated screenshots. The approved model is `gpt-6-luna`. Verify the profile's saved provider, endpoint, and exact model ID before starting a run.

For an isolated screenshot session, carry over the configured connection and model through the launcher's existing credential flow. Keep the player's saves and active session intact. If Luna is unavailable, report the blocker and preserve partial work. Do not fall back to Google Translate or a different model.
