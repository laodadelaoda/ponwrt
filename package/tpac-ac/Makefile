include $(TOPDIR)/rules.mk

PKG_NAME:=tpac-ac
PKG_VERSION:=0.1.0
PKG_RELEASE:=1
PKGARCH:=all
PKG_LICENSE:=GPL-3.0-only
PKG_LICENSE_FILES:=LICENSE
PKG_MAINTAINER:=PonWrt

include $(INCLUDE_DIR)/package.mk

TPAC_SOURCE_DIR:=$(TOPDIR)/package/network/services/tpac-ac

define Package/tpac-ac
  SECTION:=net
  CATEGORY:=Network
  TITLE:=TP-Link CAPWAP Access Point Controller
  DEPENDS:=+python3-light +python3-logging +python3-cryptography +rpcd
endef

define Package/tpac-ac/description
Standalone OpenWrt port of the TPAC CAPWAP control plane.
It manages compatible TP-Link access points without Home Assistant.
endef

define Package/tpac-ac/conffiles
/etc/config/tpac-ac
endef

define Build/Prepare
	mkdir -p $(PKG_BUILD_DIR)
	$(CP) $(TPAC_SOURCE_DIR)/files $(PKG_BUILD_DIR)/
	$(CP) $(TPAC_SOURCE_DIR)/LICENSE $(PKG_BUILD_DIR)/LICENSE
endef

define Build/Compile
endef

define Package/tpac-ac/install
	$(INSTALL_DIR) $(1)/usr/lib/tpac_ac
	$(INSTALL_DATA) $(PKG_BUILD_DIR)/files/tpac_ac/*.py $(1)/usr/lib/tpac_ac/
	$(INSTALL_DIR) $(1)/usr/sbin
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/files/tpac-acd $(1)/usr/sbin/tpac-acd
	$(INSTALL_DIR) $(1)/usr/libexec/rpcd
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/files/rpcd-tpac $(1)/usr/libexec/rpcd/tpac
	$(INSTALL_DIR) $(1)/etc/init.d $(1)/etc/config
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/files/etc/init.d/tpac-ac $(1)/etc/init.d/tpac-ac
	$(INSTALL_CONF) $(PKG_BUILD_DIR)/files/etc/config/tpac-ac $(1)/etc/config/tpac-ac
	$(INSTALL_DIR) $(1)/usr/share/rpcd/acl.d $(1)/usr/share/tpac-ac
	$(INSTALL_DATA) $(PKG_BUILD_DIR)/files/usr/share/rpcd/acl.d/luci-app-tpac-ac.json $(1)/usr/share/rpcd/acl.d/
	$(INSTALL_DATA) $(PKG_BUILD_DIR)/LICENSE $(1)/usr/share/tpac-ac/LICENSE
endef

$(eval $(call BuildPackage,tpac-ac))
