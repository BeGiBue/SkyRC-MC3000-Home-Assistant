"""Short, offline, four-slot portrait workflow for the shared card."""


def touch_flow(page):
    page.evaluate("""() => {
      window.card = document.querySelector("mc3000-card");
      card._config.reset_after = 0;
      model.actions.push(...["Normal laden", "Schnell laden", "Kapazitätstest"].map((label,i)=>({key:"x"+i,label})));
      state.models.push(...["AAP","AAA","AAAP","18","21","EneAA","LaddaAA2450"].map(key=>({...model,key})));
      for(const s of state.slots){
        s.status.occupied=true;
        const code = "AA0"+(s.slot+1);
        state.cells[code]={...cell,code};
      }
      emit();
      const send = hass.callWS;
      hass.callWS = async m => {
        if(m.type.endsWith("/plan")) return {plans:m.requests.map(r=>({...r,ok:true,action_label:"Laden",
          model_label:"NiMH AA",summary:"950 mA · 1900 mAh",warnings:["Achtung Testhinweis "+(r.slot+1)]}))};
        if(m.type.endsWith("/start")) {
          commands.push(m);
          return new Promise(ok=>window.done=()=>ok({results:m.requests.map(r=>({...r,ok:true}))}));
        }
        return send(m);
      };
    }""")

    def tap(key, extra=""):
        page.locator(f'[data-a="{key}"]{extra}').first.tap()

    def size(name):
        box = page.locator("mc3000-card").bounding_box()
        print("TouchKio", name, box["width"], box["height"], flush=True)
        assert page.evaluate("card._root.scrollWidth<=card._root.clientWidth+1")
        assert box["height"] <= 800

    tap("selall")
    tap("pad")
    size("Akkunummer")
    page.evaluate("""() => {
      const key = card.shadowRoot.querySelector('[data-d="1"]');
      const other = card.shadowRoot.querySelector('[data-slot="3"]');
      state.slots[0].status.voltage_mv += 30;
      emit();
      if (!key.isConnected || !other.isConnected) throw Error("Tasten bei Live-Update ersetzt");
    }""")
    for n in range(1, 5):
        tap("pre", '[data-k="AA"]')
        tap("dig", f'[data-d="{n}"]')
        tap("padok")
    size("Programmwahl")
    tap("act", '[data-k="charge"]')
    page.locator('[data-a="start"]').wait_for()
    size("Bestätigung")
    page.evaluate("card.hass=Object.assign(hass,{language:'en-US'})")
    size("Confirmation")
    for n in range(1, 5):
        assert page.get_by_text(f"Slot {n} · AA0{n}", exact=True).is_visible()
    page.evaluate("card.hass=Object.assign(hass,{language:'de'})")
    for n in range(1, 5):
        assert page.get_by_text(f"Schacht {n} · AA0{n}", exact=True).is_visible()
        assert page.get_by_text(f"Achtung Testhinweis {n}", exact=True).is_visible()
    tap("start")
    assert page.locator('[data-a="start"]').is_disabled()
    page.evaluate("""() => {
      card._click({target:card.shadowRoot.querySelector('[data-a="start"]')});
      done();
    }""")
    page.get_by_text("Schacht 4 läuft.", exact=True).wait_for()
    assert page.evaluate("commands.filter(m=>m.type.endsWith('/start')).length") == 1
    tap("home")
    # HA may detach and reattach the very same instance before a reply arrives.
    for delayed in (False, True):
        tap("types")
        tap("type")
        page.evaluate("""delayed => {
          window.normal = hass.callWS;
          if (delayed) hass.callWS = m => new Promise(ok => window.releasePlan = () => ok({plans:[{ok:true,slot:0}]}));
        }""", delayed)
        tap("act", '[data-k="charge"]')
        if not delayed:
            page.locator('[data-a="start"]').wait_for()
        else:
            page.get_by_text("Prüfe …", exact=True).wait_for()
        page.evaluate("""delayed => {
          hass.callWS = normal;
          card.remove();
          if (delayed) releasePlan();
          const subscribe = hass.connection.subscribeMessage;
          hass.connection.subscribeMessage = async fn => {
            listeners.add(fn);
            return () => listeners.delete(fn);
          };
          document.body.append(card);
          hass.connection.subscribeMessage = subscribe;
        }""", delayed)
        page.wait_for_function("listeners.size===1")
        assert not page.locator('[data-a="start"]').count()
        assert not page.locator('[data-a="pad"]').count()
        page.evaluate("emit()")
        page.locator('[data-a="pad"]').wait_for()
        assert page.evaluate("card._view.name==='home'")
    page.evaluate("card._config.reset_after=0.15")
    tap("pad")
    page.wait_for_function("card._view.name==='home'")
    page.evaluate("lifecycle.dispatchEvent(new Event('disconnected'))")
    assert not page.locator('[data-a="start"]').count()
    page.evaluate("state.slots[0].status.voltage_mv=1430; emit()")
    page.wait_for_function("card._state.slots[0].status.voltage_mv===1430 && listeners.size===1")
    page.evaluate("listeners.forEach(fn=>fn({closed:true}))")
    page.wait_for_function("listeners.size===0")
    page.wait_for_function("listeners.size===1 && card._state.cells?.AA01")
    page.evaluate("card.remove()")
    page.wait_for_function("listeners.size===0")
    assert not page.evaluate("commands.some(m=>m.type.endsWith('/logs'))")
