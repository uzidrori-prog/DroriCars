"""Gunicorn settings for Drori Cars in production.

Port 8100 is used because 9898 is already taken by the VINT-AGE app on the
same droplet.
"""

bind = "127.0.0.1:8100"
workers = 2
threads = 2
worker_class = "gthread"
timeout = 60
graceful_timeout = 30
keepalive = 5

accesslog = "-"
errorlog = "-"
loglevel = "info"
access_log_format = '%(h)s "%(r)s" %(s)s %(b)s %(M)sms'

proc_name = "drori-cars"
