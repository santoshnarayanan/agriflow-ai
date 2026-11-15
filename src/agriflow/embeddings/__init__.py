"""Embeddings: turning passages into vectors so similar meanings can be searched.

Voyage AI is a separate service from Claude. It is the only place in the app that calls it,
the same way claude/client.py is the only place that calls Anthropic.
"""
