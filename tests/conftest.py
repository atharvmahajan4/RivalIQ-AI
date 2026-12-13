import os, tempfile
os.environ['DATABASE_URL']='sqlite:///'+tempfile.mkdtemp(prefix='rivaliq-tests-')+'/db.sqlite'
os.environ['ALLOW_SIGNUP']='1'
os.environ['USER_API_PER_MINUTE']='1000'

os.environ["AUTH_ATTEMPTS_PER_15_MIN"]="1000"
