"""One browser per person, so their logins last across their conversations.

The allow list keeps the browser on LinkedIn. Add a host if signing in redirects
somewhere else, such as Google sign-in.

Docs: https://docs.langchain.com/langsmith/python/managed-deep-agents-browser-use
"""

from managed_deepagents import define_browser

browser = define_browser(
    scope="user"
)
