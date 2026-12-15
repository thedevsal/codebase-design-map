#!/bin/sh
. /opt/fakeapp/scripts/lib.sh
# writes into reports/ next to the app
archive "/opt/fakeapp/reports" "/var/backups/fakeapp-$(date +%F).tar.gz"
