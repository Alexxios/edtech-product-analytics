"""Import the course ZIP and allow anonymous viewing of this dashboard locally."""

import json
import os
import sys
from pathlib import Path
from zipfile import ZipFile

from superset.app import create_app


def initialize():
    from superset import db, security_manager
    from superset.commands.dashboard.importers.dispatcher import ImportDashboardsCommand
    from superset.commands.importers.v1.assets import ImportAssetsCommand
    from superset.commands.importers.v1.utils import get_contents_from_bundle
    from superset.models.dashboard import Dashboard
    from superset.utils.core import override_user

    admin = security_manager.find_user(username="admin")
    if admin is None:
        admin = security_manager.add_user(
            "admin",
            "Local",
            "Admin",
            "admin@example.invalid",
            security_manager.find_role("Admin"),
            os.environ["LOCAL_ADMIN_PASSWORD"],
        )
    dashboards = db.session.query(Dashboard).filter_by(slug="edtech-trial")
    if dashboards.first() is None or "--update" in sys.argv:
        with (
            override_user(admin),
            ZipFile(Path(__file__).with_name("edtech-dashboard.zip")) as bundle,
        ):
            contents = get_contents_from_bundle(bundle)
            if "--update" in sys.argv:
                # The dashboard importer preserves existing charts and datasets. The assets
                # importer updates all objects in this bundle, matched by their stable UUIDs.
                meta = json.loads(contents["metadata.yaml"])
                contents["metadata.yaml"] = json.dumps({**meta, "type": "assets"})
                ImportAssetsCommand(contents).run()
            else:
                ImportDashboardsCommand(contents, overwrite=True).run()
    dashboard = dashboards.one()
    public = security_manager.find_role("Public")
    if public not in dashboard.roles:
        dashboard.roles.append(public)
    dashboard.published = True
    db.session.commit()


with create_app().app_context():
    initialize()
