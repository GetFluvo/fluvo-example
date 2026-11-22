# Run through `odoo shell` (stdin): creates the demo users and an API key for
# admin, then writes the key and uid into the connection file named by $CONF.
# `env` is provided by `odoo shell`.
import os
import re

conf_path = os.environ["CONF"]

for name, login in (("Thibault", "thibault"), ("Francois", "francois")):
    if not env["res.users"].with_context(active_test=False).search([("login", "=", login)]):
        env["res.users"].create({"name": name, "login": login})

admin = env.ref("base.user_admin")
# json2 requires an API key with scope 'rpc'; sudo() allows a persistent key.
key = env["res.users.apikeys"].with_user(admin).sudo()._generate("rpc", "fluvo-example", None)
env.cr.commit()

with open(conf_path) as f:
    conf = f.read()
conf = re.sub(r"(?m)^api_key\s*=.*$", "api_key = %s" % key, conf)
conf = re.sub(r"(?m)^uid\s*=.*$", "uid = %s" % admin.id, conf)
with open(conf_path, "w") as f:
    f.write(conf)
print("API key written to %s" % conf_path)
