import logging

# Tests check many refused (403) and missing (404) pages on purpose; Django logs each with a traceback, which
# buries a real failure. Errors (500) are still printed.
logging.getLogger("django.request").setLevel(logging.ERROR)
