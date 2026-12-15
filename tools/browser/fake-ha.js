// In-memory transport. No request goes to Home Assistant or the charger.
const model = { key: "AA", label: "Test AA", chemistry: "ni", family: "ni", chem: "eneloop",
  numbered: true, mah: 1900, actions: [{key: "charge", label: "Laden"}] };
const cell = { code: "AA01", model: "AA", model_label: model.label, nominal_mah: 1900, capacity_mah: 1900 };
const config = {
  types: [model], settings: {notify_targets: [], reminder_targets: []},
  chem_labels: { eneloop: "NiMH" }, chem_groups: {eneloop:"ni"},
  rules: {ni_charge_c:0.5, ni_discharge_cut_mv:1000, ni_weak:80},
  chemistries: [{key:"ni",label:"NiMH",fields:[{key:"ni_charge_c",label:"Laden"}],weak_key:"ni_weak"}]
};
window.state = {
  connected:true, plug:{on:true,switch:"switch.lader",emergency_revision:"initial"}, models:[model], cells:{AA01:cell},
  slots: [0,1,2,3].map(slot => ({slot,status:{occupied:slot===0,status_text:"standby",
    voltage_mv:1200, current_ma:0, capacity_mah:0, time_s:0, temp_c:22}}))
};
window.commands = [];
window.listeners = new Set();
window.emit = () => listeners.forEach(fn => fn(state));
const lifecycle = new EventTarget();
window.hass = {
  states:{}, panels:{}, connection:{
    addEventListener: (...a) => lifecycle.addEventListener(...a),
    removeEventListener: (...a) => lifecycle.removeEventListener(...a),
    async subscribeMessage(fn,msg) {
      window.subscription = msg;
      listeners.add(fn);
      queueMicrotask(() => fn(state));
      return () => listeners.delete(fn);
    }
  },
  async callWS(msg) {
    const method = msg.type.split("/").pop();
    commands.push(msg);
    switch(method) {
      case "cell_resistance": return {cell:structuredClone(cell), values:[], dates:[]};
      case "cell_preview": return {};
      case "cells": return {cells:[cell],active:{}};
      case "config_get": return config;
      case "reminders": return {reminders:[{text:"Test fällig",cell:cell.code}]};
      case "notify_services": return {services:["test"]};
      case "logs": return {slots:{0:{started:1700000000,capacity_mah:1900,
        log:[[0,1200,500,0,20],[60,1250,500,8,21],[120,1300,500,16,22]]}}};
      case "curve": return {points_mv:[]};
      case "plan": return {plans:[{ok:true,slot:0,action_label:"Laden",warnings:["Achtung Testhinweis"]}]};
      case "start": return {results:[{slot:0,ok:true}]};
      case "emergency":
        state.plug = {...state.plug, on:false, emergency:msg.action==="cut", emergency_revision:msg.action};
        emit();
        return state.plug;
      case "stop": case "plug": case "banner_dismiss": case "types_save": case "config_save": return {};
      default: throw Error("Unerwarteter Aufruf " + method);
    }
  }
};
