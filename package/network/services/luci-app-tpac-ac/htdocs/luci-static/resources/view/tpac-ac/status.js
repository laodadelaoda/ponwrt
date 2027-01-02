'use strict';
'require view';
'require rpc';
'require ui';

var callStatus = rpc.declare({
	object: 'tpac',
	method: 'status'
});

var callAdopt = rpc.declare({
	object: 'tpac',
	method: 'adopt',
	params: [ 'identity' ]
});

var callForget = rpc.declare({
	object: 'tpac',
	method: 'forget',
	params: [ 'identity' ]
});

return view.extend({
	load: function() {
		return callStatus();
	},

	render: function(status) {
		var devices = (status && status.devices) || [];
		var rows = devices.map(function(device) {
			var identity = device.identity || device.base_mac || device.serial_number || '';
			var action = device.status === 'adopted'
				? E('button', {
					'class': 'cbi-button cbi-button-remove',
					'click': function() {
						return callForget(identity).then(function() {
							window.location.reload();
						});
					}
				}, _('Forget'))
				: E('button', {
					'class': 'cbi-button cbi-button-action',
					'click': function() {
						return callAdopt(identity).then(function() {
							window.location.reload();
						});
					}
				}, _('Adopt'));

			return E('tr', {}, [
				E('td', {}, device.model || device.wtp_name || _('Unknown')),
				E('td', {}, device.base_mac || identity),
				E('td', {}, device.source_ip || ''),
				E('td', {}, device.firmware || ''),
				E('td', {}, device.status || 'pending'),
				E('td', {}, action)
			]);
		});

		var tableRows = [E('tr', {}, [
			E('th', {}, _('Model')),
			E('th', {}, _('MAC / Identity')),
			E('th', {}, _('Address')),
			E('th', {}, _('Firmware')),
			E('th', {}, _('State')),
			E('th', {}, _('Action'))
		])];
		if (rows.length)
			tableRows = tableRows.concat(rows);
		else
			tableRows.push(E('tr', {}, [E('td', { 'colspan': '6' }, _('No access points discovered yet.'))]));

		return E('div', { 'class': 'cbi-map' }, [
			E('h2', {}, _('TP-Link Access Point Controller')),
			E('p', {}, _('TPAC runs as a standalone CAPWAP controller. APs are controlled only after adoption.')),
			E('p', {}, _('Controller: %s (%s)').format(
				status.ac_name || 'TL-R470GP-AC',
				status.ac_firmware || ''
			)),
			E('div', { 'class': 'cbi-section' }, [
				E('button', {
					'class': 'cbi-button cbi-button-action',
					'click': function() {
						window.location.reload();
					}
				}, _('Refresh')),
				E('table', { 'class': 'table' }, tableRows))
			])
		]);
	}
});
