"""
Defines the GeneveDevice class.

Copyright 2021 Red Hat, Inc.
Licensed under the GNU General Public License, version 2 as
published by the Free Software Foundation; see COPYING for details.
"""

__author__ = """
jtluka@redhat.com (Jan Tluka)
"""

from pyroute2.netlink import nla
from pyroute2.netlink.rtnl.ifinfmsg.plugins.geneve import geneve as GeneveNla

from lnst.Common.DeviceError import DeviceConfigError
from lnst.Common.IpAddress import ipaddress, Ip4Address
from lnst.Devices.SoftDevice import SoftDevice


class _GenevePortRange(nla):
    fields = (("low", ">H"), ("high", ">H"))

    def encode(self):
        # accept (low, high) since SoftDevice treats dict values as nested attrs
        self["low"], self["high"] = self.value
        nla.encode(self)


# pyroute2 lacks IFLA_GENEVE_PORT_RANGE; nla_map is compiled lazily on first use
if not any(attr[0] == "IFLA_GENEVE_PORT_RANGE" for attr in GeneveNla.nla_map):
    GeneveNla.nla_map = GeneveNla.nla_map + (
        ("IFLA_GENEVE_PORT_RANGE", "port_range"),
    )
    GeneveNla.port_range = _GenevePortRange
    GeneveNla._nlmsg_base__compiled_nla = False

class GeneveDevice(SoftDevice):
    _name_template = "t_gnv"
    _link_type = "geneve"

    def __init__(self, ifmanager, *args, **kwargs):
        if "external" not in kwargs:
            self._mandatory_opts = ["id", "remote"]

        super(GeneveDevice, self).__init__(ifmanager, *args, **kwargs)

    @property
    def id(self):
        try:
            return int(self._get_linkinfo_data_attr("IFLA_GENEVE_ID"))
        except:
            return None

    @id.setter
    def id(self, val):
        if int(val) < 0 or int(val) > 16777215:
            raise DeviceConfigError("Invalid value, must be 0-16777215.")

        self._set_linkinfo_data_attr("IFLA_GENEVE_ID", int(val))
        self._nl_link_sync("set")

    @property
    def remote(self):
        # TODO: pyroute defines also IFLA_GENEVE_REMOTE6, this should be handled
        try:
            return ipaddress(self._get_linkinfo_data_attr("IFLA_GENEVE_REMOTE"))
        except:
            return None

    @remote.setter
    def remote(self, val):
        addr = ipaddress(val)
        if isinstance(addr, Ip4Address):
            self._set_linkinfo_data_attr("IFLA_GENEVE_REMOTE", str(addr))
        else:
            self._set_linkinfo_data_attr("IFLA_GENEVE_REMOTE6", str(addr))
        self._nl_link_sync("set")

    @property
    def dst_port(self):
        return int(self._get_linkinfo_data_attr("IFLA_GENEVE_PORT"))

    @dst_port.setter
    def dst_port(self, val):
        self._set_linkinfo_data_attr("IFLA_GENEVE_PORT", int(val))
        self._nl_link_sync("set")

    @property
    def src_port(self):
        port_range = self._get_linkinfo_data_attr("IFLA_GENEVE_PORT_RANGE")
        if port_range is None:
            return None
        return (port_range["low"], port_range["high"])

    @src_port.setter
    def src_port(self, val):
        low, high = (int(port) for port in val)
        if not 1 <= low <= high <= 65535:
            raise DeviceConfigError(
                "Invalid source port range, must be 1-65535 with low <= high."
            )
        self._set_linkinfo_data_attr("IFLA_GENEVE_PORT_RANGE", (low, high))
        self._nl_link_sync("set")

    @property
    def external(self):
        return self._get_linkinfo_data_attr("IFLA_GENEVE_COLLECT_METADATA") is not None

    @external.setter
    def external(self, val):
        if val:
            self._set_linkinfo_data_attr("IFLA_GENEVE_COLLECT_METADATA", True)
            self._nl_link_sync("set")
