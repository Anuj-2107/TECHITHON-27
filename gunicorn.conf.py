import os

bind = '0.0.0.0:' + os.getenv('PORT', '10000')
workers = int(os.getenv('WEB_CONCURRENCY', '1'))
timeout = 90
graceful_timeout = 30
accesslog = '-'
# Do not record URLs/query strings or cookies in access logs.
access_log_format = '%(m)s %(s)s %(D)s'
errorlog = '-'
