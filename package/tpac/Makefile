include $(TOPDIR)/rules.mk

PKG_NAME:=tpac
PKG_VERSION:=26.12.31-1034
PKG_RELEASE:=1
PKG_SOURCE_PROTO:=git
PKG_SOURCE_URL:=https://github.com/janlay/tpac.git
PKG_SOURCE_DATE:=2026-12-31
PKG_SOURCE_VERSION:=fb8412af2a0eb1c60a5c99122a6b9045d17a08bb
PKG_MIRROR_HASH:=skip
PKG_SOURCE_SUBDIR:=$(PKG_NAME)-$(PKG_VERSION)
PKG_LICENSE:=GPL-3.0-only
PKG_LICENSE_FILES:=LICENSE
PKG_MAINTAINER:=PonWrt

include $(INCLUDE_DIR)/package.mk
include $(TOPDIR)/feeds/packages/lang/python/python3-package.mk

TPAC_MODULES:=capwap.py capwap_control.py certificate.py config_file.py control.py controller.py dtls.py identity.py led.py stations.py storage.py tls.py upgrade.py wifi_profile.py

define Package/tpac
  SECTION:=net
  CATEGORY:=Network
  TITLE:=TP-Link FIT Access Controller
  URL:=https://github.com/janlay/tpac
  DEPENDS:=+python3-light +python3-logging +python3-cryptography
endef

define Package/tpac/description
  Standalone TP-Link FIT AP software controller based on the TPAC protocol
  implementation. CAPWAP/DTLS control, AP discovery/adoption, WLAN profiles
  and station tracking. The service is disabled until explicitly enabled.
endef

define Package/tpac/conffiles
/etc/config/tpac
endef

define Build/Compile
endef

define Package/tpac/install
	$(INSTALL_DIR) $(1)$(PYTHON3_PKG_DIR)/tpac
	$(INSTALL_DATA) ./files/__init__.py $(1)$(PYTHON3_PKG_DIR)/tpac/__init__.py
	for file in $(TPAC_MODULES); do \
		$(INSTALL_DATA) $(PKG_BUILD_DIR)/custom_components/tpac/$$file $(1)$(PYTHON3_PKG_DIR)/tpac/; \
	done
	$(INSTALL_DATA) ./files/const.py $(1)$(PYTHON3_PKG_DIR)/tpac/const.py
	$(INSTALL_DATA) ./files/daemon.py $(1)$(PYTHON3_PKG_DIR)/tpac/daemon.py
	$(INSTALL_DIR) $(1)/etc/config $(1)/etc/init.d $(1)/usr/libexec
	$(INSTALL_CONF) ./files/tpac.config $(1)/etc/config/tpac
	$(INSTALL_BIN) ./files/tpac.init $(1)/etc/init.d/tpac
	$(INSTALL_BIN) ./files/tpac-rpc $(1)/usr/libexec/tpac-rpc
endef

$(eval $(call BuildPackage,tpac))

define Package/luci-app-tpac
  SECTION:=luci
  CATEGORY:=LuCI
  SUBMENU:=3. Applications
  TITLE:=TP-Link AC Controller
  DEPENDS:=+tpac +luci-base +rpcd-mod-file
endef

define Package/luci-app-tpac/install
	$(INSTALL_DIR) $(1)/www/luci-static/resources/view/tpac
	$(INSTALL_DATA) ./files/status.js $(1)/www/luci-static/resources/view/tpac/status.js
	$(INSTALL_DIR) $(1)/usr/share/luci/menu.d $(1)/usr/share/rpcd/acl.d
	$(INSTALL_DATA) ./files/menu.json $(1)/usr/share/luci/menu.d/luci-app-tpac.json
	$(INSTALL_DATA) ./files/acl.json $(1)/usr/share/rpcd/acl.d/luci-app-tpac.json
endef

$(eval $(call BuildPackage,luci-app-tpac))
