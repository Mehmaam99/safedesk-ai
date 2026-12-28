from safedesk.middleware import is_private_url

print("127.0.0.1 blocked:", is_private_url("http://127.0.0.1"))
print("public blocked:", is_private_url("https://example.com"))