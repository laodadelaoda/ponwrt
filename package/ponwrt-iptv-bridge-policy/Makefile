include $(TOPDIR)/rules.mk

PKG_NAME:=ponwrt-iptv-bridge-policy
PKG_RELEASE:=1

include $(INCLUDE_DIR)/package.mk

define Package/ponwrt-iptv-bridge-policy
  SECTION:=utils
  CATEGORY:=Utilities
  TITLE:=PonWrt IPTV bridge port policy
  DEPENDS:=+ip-full
endef

define Package/ponwrt-iptv-bridge-policy/description
Apply the IPTV multicast bridge-port learning and unknown-unicast flood
policy whenever the luci_iptv network interface comes up.
endef

define Build/Compile
endef

define Package/ponwrt-iptv-bridge-policy/install
	$(INSTALL_DIR) $(1)/etc/hotplug.d/iface
	$(INSTALL_BIN) ./files/95-iptv-bridge-port $(1)/etc/hotplug.d/iface/95-iptv-bridge-port
endef

$(eval $(call BuildPackage,ponwrt-iptv-bridge-policy))
