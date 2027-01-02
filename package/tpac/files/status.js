'use strict';
'require view';
'require rpc';
'require ui';

const exec = rpc.declare({
	object: 'file',
	method: 'exec',
	params: [ 'command', 'params' ],
	expect: { code: 0 }
});

function api(request) {
	return exec('/usr/libexec/tpac-rpc', [ JSON.stringify(request) ]).then(function(result) {
		if (!result || result.code !== 0)
			throw new Error(result?.stderr || 'TPAC RPC 调用失败');
		const response = JSON.parse(result.stdout || '{}');
		if (!response.ok)
			throw new Error(response.error || 'TPAC 请求失败');
		return response.result;
	});
}

return view.extend({
	load: function() {
		return api({ action: 'status' }).catch(function(error) {
			return { error: error.message, devices: [], profiles: [], sessions: [], stats: {} };
		});
	},

	render: function(data) {
		const self = this;
		const root = E('div', { 'class': 'cbi-map' });
		const header = E('h2', {}, 'TP-Link AC 控制器');
		const refresh = E('button', { 'class': 'btn', 'data-action': 'refresh' }, '刷新状态');
		const note = E('p', { 'class': 'cbi-section-descr' },
			'软件 AC，用于集中管理 TP-Link FIT 模式 AP。服务由 /etc/config/tpac 控制。');
		const summary = E('div', { 'class': 'alert-message' },
			data.error
				? 'TPAC 服务未运行：' + data.error + '。请在 SSH 中执行 uci set tpac.main.enabled=1、uci commit tpac、/etc/init.d/tpac enable、/etc/init.d/tpac restart。'
				: 'AP 发现监听 UDP 5246。必要时请配置 DHCP Option 138 或在 AP 上指定 AC 地址；本应用不会自动修改 DHCP 配置。');
		const table = E('table', { 'class': 'table cbi-section-table' }, [
			E('tr', { 'class': 'tr table-titles' }, [
				E('th', { 'class': 'th' }, 'AP / 标识'),
				E('th', { 'class': 'th' }, '型号 / 固件'),
				E('th', { 'class': 'th' }, '地址'),
				E('th', { 'class': 'th' }, '客户端'),
				E('th', { 'class': 'th' }, '状态'),
				E('th', { 'class': 'th' }, '操作')
			])
		]);

		(data.devices || []).forEach(function(ap) {
			const identity = ap.identity || ap.base_mac || ap.source_ip;
			const adopted = ap.status === 'adopted';
			const state = adopted ? (ap.connected ? '已接管 / 在线' : '已接管 / 离线') : '待接管';
			const actions = [];
			if (!adopted)
				actions.push(E('button', { 'class': 'btn cbi-button cbi-button-action', 'data-action': 'adopt', 'data-id': identity }, '接管'));
			else {
				actions.push(E('button', { 'class': 'btn cbi-button', 'data-action': 'reboot', 'data-id': identity }, '重启'));
				actions.push(E('button', { 'class': 'btn cbi-button cbi-button-remove', 'data-action': 'forget', 'data-id': identity }, '释放'));
			}
			table.appendChild(E('tr', { 'class': 'tr' }, [
				E('td', { 'class': 'td' }, [ E('strong', {}, ap.wtp_name || identity), E('br'), E('small', {}, identity) ]),
				E('td', { 'class': 'td' }, [ ap.model || '-', E('br'), E('small', {}, ap.firmware || '-') ]),
				E('td', { 'class': 'td' }, ap.source_ip || '-'),
				E('td', { 'class': 'td' }, String((ap.stations || []).length)),
				E('td', { 'class': 'td' }, state),
				E('td', { 'class': 'td' }, actions)
			]));
		});
		if (!(data.devices || []).length)
			table.appendChild(E('tr', {}, E('td', { 'colspan': '6' }, '尚未发现 AP。请确认 AP 与 PonWrt 管理网络互通。')));

		const stations = [];
		(data.devices || []).forEach(function(ap) {
			(ap.stations || []).forEach(function(sta) {
				stations.push(E('tr', { 'class': 'tr' }, [
					E('td', { 'class': 'td' }, ap.wtp_name || ap.identity || '-'),
					E('td', { 'class': 'td' }, sta.mac || '-'),
					E('td', { 'class': 'td' }, sta.ip || '-'),
					E('td', { 'class': 'td' }, sta.ssid || '-'),
					E('td', { 'class': 'td' }, sta.rssi != null ? sta.rssi + ' dBm' : '-')
				]));
			});
		});
		const stationTable = E('table', { 'class': 'table cbi-section-table' }, [
			E('tr', { 'class': 'tr table-titles' }, [
				E('th', { 'class': 'th' }, '所属 AP'),
				E('th', { 'class': 'th' }, '客户端 MAC'),
				E('th', { 'class': 'th' }, 'IP 地址'),
				E('th', { 'class': 'th' }, 'SSID'),
				E('th', { 'class': 'th' }, 'RSSI')
			]),
			...stations
		]);
		if (!stations.length)
			stationTable.appendChild(E('tr', {}, E('td', { 'colspan': '5' }, '当前没有已上报的无线客户端。')));

		const profileSection = E('div', { 'class': 'cbi-section' }, [
			E('h3', {}, '无线配置模板'),
			E('p', {}, '创建一个双频 WPA2-PSK 配置模板，并下发给所有已接管 AP。VLAN 0 表示不打标签。'),
			E('div', { 'class': 'table' }, [
				E('label', { 'for': 'tpac-profile-name' }, '模板名称'),
				E('input', { 'id': 'tpac-profile-name', 'class': 'cbi-input-text', 'value': 'home' }),
				E('label', { 'for': 'tpac-ssid' }, 'SSID'),
				E('input', { 'id': 'tpac-ssid', 'class': 'cbi-input-text', 'placeholder': 'Home' }),
				E('label', { 'for': 'tpac-password' }, 'WPA2 密码'),
				E('input', { 'id': 'tpac-password', 'class': 'cbi-input-text', 'type': 'password', 'autocomplete': 'new-password' }),
				E('label', { 'for': 'tpac-vlan' }, 'VLAN ID（0-4094）'),
				E('input', { 'id': 'tpac-vlan', 'class': 'cbi-input-text', 'type': 'number', 'min': '0', 'max': '4094', 'value': '0' }),
				E('button', { 'class': 'btn cbi-button cbi-button-positive', 'data-action': 'save-profile' }, '保存并下发给已接管 AP')
			]),
			E('ul', {}, (data.profiles || []).map(function(profile) {
				return E('li', {}, profile.name + (profile.builtin ? '（内置）' : ''));
			}))
		]);

		root.append(header, refresh, note, summary, table,
			E('h3', {}, '无线客户端'), stationTable, profileSection);
		root.addEventListener('click', function(ev) {
			const button = ev.target.closest('[data-action]');
			if (!button) return;
			const action = button.dataset.action;
			if (action === 'refresh') {
				api({ action: 'status' }).then(function(updated) {
					root.replaceWith(self.render(updated));
				}).catch(function(error) {
					ui.addNotification(null, E('p', {}, error.message), 'error');
				});
				return;
			}
			if (action === 'save-profile') {
				const name = root.querySelector('#tpac-profile-name').value.trim();
				const ssid = root.querySelector('#tpac-ssid').value;
				const password = root.querySelector('#tpac-password').value;
				const vlan = Number(root.querySelector('#tpac-vlan').value || 0);
				if (!name || name === 'default' || !ssid || password.length < 8 || password.length > 63 || !Number.isInteger(vlan) || vlan < 0 || vlan > 4094) {
					ui.addNotification(null, E('p', {}, '请填写有效模板名、SSID、8-63 字节 WPA2 密码和 0-4094 VLAN。'), 'error');
					return;
				}
				const networks = {
					radio1_wlan1: { ssid: ssid, password: password, vlan: vlan, enabled: true },
					radio2_wlan1: { ssid: ssid, password: password, vlan: vlan, enabled: true }
				};
				api({ action: 'save_profile', name: name, networks: networks }).then(function() {
					const identities = (data.devices || []).filter(ap => ap.status === 'adopted').map(ap => ap.identity);
					return Promise.all(identities.map(identity => api({ action: 'assign_profiles', identity: identity, names: [ name ] })));
				}).then(function() {
					ui.addNotification(null, E('p', {}, '配置模板已保存并下发。'), 'success');
					return api({ action: 'status' });
				}).then(function(updated) { root.replaceWith(self.render(updated)); })
				  .catch(function(error) { ui.addNotification(null, E('p', error.message), 'error'); });
				return;
			}
			const identity = button.dataset.id;
			const perform = function() {
				api({ action: action, identity: identity }).then(function() {
					ui.addNotification(null, E('p', {}, '请求已接受。'), 'success');
					return api({ action: 'status' });
				}).then(function(updated) { root.replaceWith(self.render(updated)); })
				  .catch(function(error) { ui.addNotification(null, E('p', error.message), 'error'); });
			};
			if (action === 'reboot' || action === 'forget') {
				ui.showModal('确认操作', [
					E('p', action === 'reboot' ? '确定重启这台 AP？' : '确定释放这台 AP？'),
					E('div', { 'class': 'right' }, [
						E('button', { 'class': 'btn', 'click': ui.hideModal }, '取消'),
						E('button', { 'class': 'btn cbi-button-negative', 'click': function() { ui.hideModal(); perform(); } }, '确认')
					])
				]);
			} else {
				perform();
			}
		});
		return root;
	}
});
