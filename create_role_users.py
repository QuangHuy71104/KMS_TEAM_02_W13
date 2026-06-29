ROLE_USERS = [
    {
        "name": "IT Staff",
        "login": "it",
        "email": "it@example.local",
        "password": "it",
        "groups": [
            "base.group_user",
            "kms_rag_livechat.group_kms_it_staff",
            "knowledge_ce.knowledge_group_user",
        ],
    },
    {
        "name": "Sales User",
        "login": "sales",
        "email": "sales@example.local",
        "password": "sales",
        "groups": [
            "base.group_user",
            "kms_rag_livechat.group_kms_sales",
            "knowledge_ce.knowledge_group_user",
            "sales_team.group_sale_salesman",
        ],
    },
    {
        "name": "HR Manager",
        "login": "hr",
        "email": "hr@example.local",
        "password": "hr",
        "groups": [
            "base.group_user",
            "kms_rag_livechat.group_kms_hr_manager",
            "knowledge_ce.knowledge_group_user",
            "hr.group_hr_user",
        ],
    },
    {
        "name": "Customer Service",
        "login": "customer_service",
        "email": "customer_service@example.local",
        "password": "customer_service",
        "groups": [
            "base.group_user",
            "helpdesk_ce.group_helpdesk_user",
            "knowledge_ce.knowledge_group_user",
        ],
    },
]


def resolve_groups(xmlids):
    groups = env["res.groups"].sudo()
    for xmlid in xmlids:
        try:
            groups |= env.ref(xmlid).sudo()
        except ValueError:
            print(f"[WARN] Missing group XMLID: {xmlid}")
    return groups


Users = env["res.users"].with_context(no_reset_password=True).sudo()

for user_data in ROLE_USERS:
    groups = resolve_groups(user_data["groups"])
    values = {
        "name": user_data["name"],
        "login": user_data["login"],
        "email": user_data["email"],
        "password": user_data["password"],
        "groups_id": [(6, 0, groups.ids)],
    }
    user = Users.search([("login", "=", user_data["login"])], limit=1)
    if user:
        user.write(values)
        action = "updated"
    else:
        user = Users.create(values)
        action = "created"
    print(f"[OK] {action}: {user.login} / {user_data['password']} -> {user.name}")

env.cr.commit()
print("[DONE] Role users are ready.")
