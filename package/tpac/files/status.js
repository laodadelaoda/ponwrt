'use strict';
'require view';
'require rpc';
'require ui';
'require poll';

const exec = rpc.declare({
	object: 'file',
	method: 'exec',
	params: [ 'command', 'params' ],
	expect: { code: 0 }
});

function api(request) {
	return exec('/usr/libexec/tpac-rpc', [ JSON.stringify(request) ]).then(function(result) {
		if (!result || result.code !== 0)
			throw new Error(result?.stderr || 'TPAC RPC failed');
		const response = JSON.parse(result.stdout || '{}');
		if (!response.ok)
			throw new Error(response.error || 'TPAC request failed');
		return response.result;
	});
}

return view.extend({
	load: function() {
		return api({ action: 'status' });
	},

	render: function(data) {
		const self = this;
		const root = E('div', { 'class': 'cbi-map' });
		const header = E('h2', {}, _('TP-Link AC Controller'));
		const note = E('p', { 'class': 'cbi-section-descr' },
			_('Software AC for TP-Link FIT access points. The service is controlled by /etc/config/tpac.'));
		const summary = E('div', { 'class': 'alert-message' },
			_('AP discovery listens on UDP 5246. Configure DHCP Option 138 or the AP controller address when required; this app does not change DHCP settings automatically.'));
		const table = E('table', { 'class': 'table cbi-section-table' }, [
			E('tr', { 'class': 'tr table-titles' }, [
				E('th', { 'class': 'th' }, _('AP / Identity')),
				E('th', { 'class': 'th' }, _('Model / Firmware')),
				E('th', { 'class': 'th' }, _('Address')),
				E('th', { 'class': 'th' }, _('State')),
				E('th', { 'class': 'th' }, _('Actions'))
			])
		]);

		(data.devices || []).forEach(function(ap) {
			const identity = ap.identity || ap.base_mac || ap.source_ip;
			const adopted = ap.status === 'adopted';
			const state = adopted ? (ap.connected ? _('Connected') : _('Adopted / offline')) : _('Pending adoption');
			const actions = [];
			if (!adopted)
				actions.push(E('button', { 'class': 'btn cbi-button cbi-button-action', 'data-action': 'adopt', 'data-id': identity }, _('Adopt')));
			else {
				actions.push(E('button', { 'class': 'btn cbi-button', 'data-action': 'reboot', 'data-id': identity }, _('Reboot')));
				actions.push(E('button', { 'class': 'btn cbi-button cbi-button-remove', 'data-action': 'forget', 'data-id': identity }, _('Forget')));
			}
			const tr = E('tr', { 'class': 'tr' }, [
				E('td', { 'class': 'td' }, [ E('strong', {}, ap.wtp_name || identity), E('br'), E('small', {}, identity) ]),
				E('td', { 'class': 'td' }, [ ap.model || '-', E('br'), E('small', {}, ap.firmware || '-') ]),
				E('td', { 'class': 'td' }, ap.source_ip || '-'),
				E('td', { 'class': 'td' }, state),
				E('td', { 'class': 'td' }, actions)
			]);
			table.appendChild(tr);
		});
		if (!(data.devices || []).length)
			table.appendChild(E('tr', {}, E('td', { 'colspan': '5' }, _('No access points discovered yet.'))));

		const profileSection = E('div', { 'class': 'cbi-section' }, [
			E('h3', {}, _('Wi-Fi profiles')),
			E('p', {}, _('Create a dual-band WPA2-PSK profile and assign it to adopted APs. VLAN is optional (0 means untagged).')),
			E('div', { 'class': 'table' }, [
				E('label', { 'for': 'tpac-profile-name' }, _('Profile name')),
				E('input', { 'id': 'tpac-profile-name', 'class': 'cbi-input-text', 'value': 'home' }),
				E('label', { 'for': 'tpac-ssid' }, _('SSID')),
				E('input', { 'id': 'tpac-ssid', 'class': 'cbi-input-text', 'placeholder': 'Home' }),
				E('label', { 'for': 'tpac-password' }, _('WPA2 password')),
				E('input', { 'id': 'tpac-password', 'class': 'cbi-input-text', 'type': 'password', 'autocomplete': 'new-password' }),
				E('label', { 'for': 'tpac-vlan' }, _('VLAN ID (0-4094)')),
				E('input', { 'id': 'tpac-vlan', 'class': 'cbi-input-text', 'type': 'number', 'min': '0', 'max': '4094', 'value': '0' }),
				E('button', { 'class': 'btn cbi-button cbi-button-positive', 'data-action': 'save-profile' }, _('Save profile and assign to adopted APs'))
			]),
			E('ul', {}, (data.profiles || []).map(function(profile) {
				return E('li', {}, profile.name + (profile.builtin ? ' (' + _('built-in') + ')' : ''));
			}))
		]);

		root.append(header, note, summary, table, profileSection);
		root.addEventListener('click', function(ev) {
			const button = ev.target.closest('[data-action]');
			if (!button) return;
			const action = button.dataset.action;
			if (action === 'save-profile') {
				const name = root.querySelector('#tpac-profile-name').value.trim();
				const ssid = root.querySelector('#tpac-ssid').value;
				const password = root.querySelector('#tpac-password').value;
				const vlan = Number(root.querySelector('#tpac-vlan').value || 0);
				if (!name || !ssid || password.length < 8 || password.length > 63 || !Number.isInteger(vlan) || vlan < 0 || vlan > 4094) {
					ui.addNotification(null, E('p', _('Enter a profile name, SSID, WPA2 password (8-63 characters), and VLAN 0-4094.')), 'error');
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
					ui.addNotification(null, E('p', _('Profile saved and assigned.')), 'success');
					return api({ action: 'status' });
				}).then(function(updated) { self.render(updated); })
				  .catch(function(error) { ui.addNotification(null, E('p', error.message), 'error'); });
				return;
			}
			const identity = button.dataset.id;
			const perform = function() {
				api({ action: action, identity: identity }).then(function() {
					ui.addNotification(null, E('p', _('Request accepted.')), 'success');
					return api({ action: 'status' });
				}).then(function(updated) { self.render(updated); })
				  .catch(function(error) { ui.addNotification(null, E('p', error.message), 'error'); });
			};
			if (action === 'reboot' || action === 'forget') {
				ui.showModal(_('Confirm'), [
					E('p', action === 'reboot' ? _('Reboot this access point?') : _('Forget this access point?')),
					E('div', { 'class': 'right' }, [
						E('button', { 'class': 'btn', 'click': ui.hideModal }, _('Cancel')),
						E('button', { 'class': 'btn cbi-button-negative', 'click': function() { ui.hideModal(); perform(); } }, _('Confirm'))
					])
				]);
			} else {
				perform();
			}
		});
		poll.add(function() {
			return api({ action: 'status' }).then(function(updated) {
				if (!document.hidden)
					self.render(updated);
			}).catch(function() {});
		}, 10);
		return root;
	}
});
