include $(TOPDIR)/rules.mk

PKG_NAME:=luci-app-tpac-ac
PKG_VERSION:=0.1.0
PKG_RELEASE:=1
PKGARCH:=all
PKG_LICENSE:=GPL-3.0-only
PKG_MAINTAINER:=PonWrt

include $(INCLUDE_DIR)/package.mk

TPAC_LUCI_SOURCE_DIR:=$(TOPDIR)/package/network/services/luci-app-tpac-ac

define Package/luci-app-tpac-ac
  SECTION:=luci
  CATEGORY:=LuCI
  SUBMENU:=3. Applications
  TITLE:=LuCI support for TPAC Access Point Controller
  DEPENDS:=+luci-base +tpac-ac
endef

define Package/luci-app-tpac-ac/description
LuCI interface for discovering, adopting, and forgetting compatible TP-Link APs.
endef

define Build/Compile
endef

define Package/luci-app-tpac-ac/install
	$(INSTALL_DIR) $(1)/www/luci-static/resources/view/tpac-ac
	$(INSTALL_DATA) $(TPAC_LUCI_SOURCE_DIR)/htdocs/luci-static/resources/view/tpac-ac/status.js $(1)/www/luci-static/resources/view/tpac-ac/status.js
	$(INSTALL_DIR) $(1)/usr/share/luci/menu.d
	$(INSTALL_DATA) $(TPAC_LUCI_SOURCE_DIR)/root/usr/share/luci/menu.d/luci-app-tpac-ac.json $(1)/usr/share/luci/menu.d/luci-app-tpac-ac.json
endef

$(eval $(call BuildPackage,luci-app-tpac-ac))
