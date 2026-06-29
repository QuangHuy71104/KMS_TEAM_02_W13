FROM postgres:18

USER root

COPY odoo17_latest_with_website.dump /seed/odoo17_latest_with_website.dump
COPY filestore/odoo17 /seed/filestore/odoo17
COPY restore_odoo_data.sh /usr/local/bin/restore_odoo_data.sh

RUN chmod +x /usr/local/bin/restore_odoo_data.sh

ENTRYPOINT ["/usr/local/bin/restore_odoo_data.sh"]
