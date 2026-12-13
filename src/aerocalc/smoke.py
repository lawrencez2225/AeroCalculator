"""End-to-end acceptance harness, also run inside both packaged executables."""
from __future__ import annotations
from pathlib import Path
import math
import os
import sys
import time
import traceback

from .core import assets, home, read, write, digest, solvers


def require(condition,message):
    if not condition:
        raise RuntimeError(message)


def run(out):
    out=out.resolve()
    out.mkdir(exist_ok=True,parents=True)
    status=out/"smoke.json"
    record={"ok":False,"home":str(home()),"solvers":str(solvers()),"steps":[],"errors":[]}
    def mark(s):
        record["steps"].append(s)
        write(status,record)
        if sys.stdout is not None:
            print(s,flush=True)
    def hook(kind,value,tb):
        record["errors"].append("".join(traceback.format_exception(kind,value,tb)))
        write(status,record)
    sys.excepthook=hook
    try:
        # The smoke command must never edit previously saved projects.
        from .app import MainWindow,application
        from .widgets import ModelCard
        from .workspace import Project,Library,import_parameters
        from .dialogs import History,Resources,Guide,ProjectName
        from .results import CompareView
        from .report import export
        from .config import defaults,validate,MODULES
        from .art import illustration
        import platform
        record.update(platform=platform.platform(),machine=platform.machine(),frozen=bool(getattr(sys,"frozen",False)))
        app=application()
        record["version"]=app.applicationVersion()
        if "--portable" in sys.argv:
            require(home()==Path(sys.executable).resolve().parent/"AeroData","Portable storage is not local")
        mark("Qt ready")
        for file,key in (("naca2412.dat","airfoil"),("wing.json","wing"),("turbofan.json","engine")):
            model,params=import_parameters(assets()/"examples"/file)
            require(model==key,"Unexpected example: "+file)
            validate(key,defaults(key)|params)
        mark("Import all bundled examples")
        project=Project.new(Library(),"Aero Study 01",out/"中文 case.aero")
        w=MainWindow(testing=True)
        w.attach(project,None)
        w.resize(1280,812)
        if w.lang!="zh":
            w.switch_language()
        if w.pro:
            w.set_mode(False)
        if w.theme.dark:
            w.switch_theme()
        w.show()
        def events():
            app.processEvents()
            require(not record["errors"] and not w.errors, str(record["errors"]+w.errors)[:1200])
        def check_inputs():
            """Measure actual laid-out rows, including folded and conditional fields."""
            form=w.page.form
            if not form or not form.controls:
                return
            from .widgets import Choice
            for _ in range(3):
                events()
            offsets=set()
            for key,control in form.controls.items():
                name=f"{w.view}/{key} ({w.lang}, pro={w.pro})"
                require((control.width(),control.height())==(180,32),"Field size "+name)
                if isinstance(control,Choice):
                    metrics=control.fontMetrics()
                    for i in range(control.count()):
                        require(metrics.horizontalAdvance(control.itemText(i))+26<=control.width(),
                                "Option too long "+name+" "+control.itemText(i))
                if not control.isVisible():
                    continue
                units=form.rows[key].layout().itemAt(2).widget()
                if key=="naca":
                    require(units.fontMetrics().horizontalAdvance(units.text())+
                            units.iconSize().width()+5<=units.width(),"NACA menu clipped "+name)
                offsets.add((control.x(),units.x()))
                require(units.x()>=control.x()+control.width() and
                        units.x()+units.width()<=form.rows[key].width(),"Unit clipping "+name)
            require(len(offsets)<=1,"Misaligned fields "+w.view+" "+str(offsets))
            require(not form.scroller.horizontalScrollBar().maximum(),"Hidden form overflow "+w.view)
            record.setdefault("input_sizes",{})[f"{w.view}-{w.lang}-{'pro' if w.pro else 'guided'}"]=[
                180,32,len(form.controls)]
        def check_pickers(*controls):
            for _ in range(3):
                events()
            for control in controls:
                require(control.isVisible() and (control.width(),control.height())==(180,32),
                        f"Result picker size {control.currentText()} {control.size()}")
                require(control.toolTip()==control.currentText(),"Missing full selector text")
        def shot(name):
            for _ in range(4):
                events()
                time.sleep(.025)
            # Qt can misread the GL child on a high-DPI Windows desktop when
            # QWidget.grab() initiates the first readback. Resolve its frame
            # before asking Qt to composite the whole window for the evidence.
            if name == "wing" and hasattr(w.page.drawing, "grabFramebuffer"):
                drawing = w.page.drawing
                require(drawing.isValid(), "Invalid wing OpenGL context")
                require(not drawing.grabFramebuffer().isNull(), "Missing wing framebuffer")
            require(w.grab().save(str(out/(name+".png"))),"Screenshot unavailable")
        def finish(timeout=180):
            end=time.monotonic()+timeout
            while w.queue.busy:
                events()
                require(time.monotonic()<end,"Worker did not exit")
                time.sleep(.025)
            events()
        w.notify(w.t("准备就绪   ·   本地计算|Ready   ·   Local computation"))
        shot("home")
        require({card.key for card in w.page.findChildren(ModelCard)} == MODULES.keys(), "Missing card")
        for key in MODULES:
            img = illustration(key)
            require(not img.isNull() and img.hasAlphaChannel() and img.width() > img.height()
                    and img.pixelColor(0,0).alpha() == 0, "Invalid artwork for "+key)
        mark("Nine bundled illustrations")
        w.switch_theme()
        shot("home-dark")
        w.switch_theme()
        untouched=digest(project.values)
        w.page.tutorial_button.click()
        require(w.view=="airfoil" and w.tutorial_step==0,"Home tutorial did not open")
        shot("tutorial")
        fields=w.page.form
        initial_x=fields.controls["naca"].x()
        fields.toggle()
        check_inputs()
        require(fields.controls["naca"].x()==initial_x,"Scroll bar displaced the input column")
        fields.toggle()
        check_inputs()
        w.page.tutorial.forward.click()
        w.switch_language()
        require(w.tutorial_step==1 and "Run" in w.page.tutorial.body.text(),"Lost tutorial step")
        w.page.tutorial.back.click()
        for module in MODULES:
            w.navigate(module)
            require(w.tutorial_step==0,"Wrong module lesson")
            check_inputs()
            for step in range(5):
                require(w.tutorial_step==step and w.page.tutorial.body.text(),"Missing tutorial text")
                if step!=4:
                    w.page.tutorial.forward.click()
        w.page.tutorial.forward.click()
        require(w.tutorial_step is None and digest(project.values)==untouched,"Tutorial modified inputs")
        w.resize(970,605)
        w.set_mode(True)
        for language in ("en","zh"):
            if w.lang!=language:
                w.switch_language()
            for module in MODULES:
                w.navigate(module)
                form=w.page.form
                expanded=form.expanded
                if not expanded:
                    form.toggle()
                check_inputs()
                if module=="engine" and language=="en":
                    shot("compact")
                if not expanded:
                    form.toggle()
        w.resize(1280,812)
        w.set_mode(False)
        require(digest(project.values)==untouched,"Layout check changed inputs")
        mark("Aligned numeric, NACA and choice inputs")
        w.navigate(None)
        for text in ("喷管","nozzle"):
            new=ProjectName(w)
            new.show()
            events()
            require((new.name.width(),new.name.height())==(180,32),"Project name size")
            new.name.setText("   ")
            require(not new.create.isEnabled(),"Blank project name accepted")
            new.name.setText(text)
            new.create.click()
            require(new.result() and new.name.text()==text,"Project name was not accepted")
            new.deleteLater()
            guide=Guide(w)
            guide.show()
            events()
            require((guide.search.width(),guide.search.height())==(180,32),"Guide search size")
            guide.search.setText(text)
            guide.find()
            require(guide.reader.textCursor().hasSelection(),"Missing offline help")
            require("63-412" in guide.reader.toPlainText() and "23112" in guide.reader.toPlainText(),
                    "Missing NACA tutorial in packaged help")
            guide.tutorial_button.click()
            require(w.tutorial_step==0,"Guide tutorial did not open")
            w.page.tutorial.leave.click()
            guide.deleteLater()
            w.switch_language()
        mark("Aligned project name and guide search inputs")
        mark("Bilingual offline help and nine tutorials")
        mark("Home")
        results={}
        for key in ("airfoil","wing","cycle","flow","nozzle","jet","fan","engine","verify"):
            w.navigate(key)
            check_inputs()
            if key=="airfoil":
                w.page.form.controls["iterations"].setText("220")
                w.set_mode(True)
                w.switch_language()
                w.set_mode(False)
                w.switch_language()
                require(project.values[key]["iterations"]==220,"Lost advanced control")
                shot("guided")
                w.start_tutorial()
            if key=="wing":
                shot("wing")
                drawing=w.page.drawing
                record["wing_view"]=type(drawing).__name__
                require(len(drawing.mesh)>0,"Missing 3D wing geometry")
            w.set_step(1)
            w.page.run_button.click()
            finish()
            task=project.latest(key)
            require(task is not None,"No result for "+key)
            result=project.result(task)
            require(w.page.result_view and w.page.result_view.result==result,"Stale result panel")
            results[key]=result
            if key=="airfoil":
                require(w.tutorial_step==2 and "0.2384" in w.page.tutorial.body.text(),
                        "Did not advance to result interpretation")
                w.page.tutorial.leave.click()
                initial=digest(result)
                w.page.result_view.charts.choice.setCurrentIndex(5)
                w.page.result_view.charts.profile.setCurrentIndex(2)
                require(w.page.result_view.measurements[1].text()=="0.2384","Pressure panel summary mismatch")
                require(len(w.page.result_view.charts.chart["series"])==2,"Cp surfaces were not separated")
                w.set_mode(True)
                w.switch_language()
                w.switch_theme()
                shot("professional")
                charts=w.page.result_view.charts
                check_pickers(charts.choice,charts.profile)
                require(digest(w.page.result_view.result)==initial,"Mode changed output")
                require(w.page.result_view.measurements[1].text()=="0.2384","Lost selected profile")
                w.page.form.controls["start"].setText("-1.5")
                require(w.page.stack.currentWidget()==w.page.intro and not w.page.export_button.isEnabled(),"Stale result visible")
                w.page.form.controls["start"].setText("-2")
                require(w.page.stack.currentWidget()==w.page.result_view,"Matching result not restored")
                w.page.form.controls["end"].setText("-")
                w.set_mode(False)
                require(w.page.form and not w.page.run_button.isEnabled(),"Invalid draft hidden by a mode change")
                fields=w.page.form.controls
                fields["study"].setCurrentIndex(fields["study"].findData("cl"))
                require(w.page.run_button.isEnabled(),"Inactive sweep field blocked a CL case")
                fields["study"].setCurrentIndex(fields["study"].findData("alpha"))
                require(fields["end"].text()=="-" and not w.page.run_button.isEnabled(),"Lost sweep draft")
                fields["end"].setText(str(defaults("airfoil")["end"]))
                w.set_mode(True)
                w.switch_language()
                w.switch_theme()
                w.set_mode(False)
                for ext in ("png","svg","pdf","csv","html","json"):
                    path=out/("导出 1."+ext)
                    export(path,result,"zh",chart=result["charts"][5],table="polar")
                    require(path.stat().st_size>60,"Empty "+ext)
                require(read(out/"导出 1.json")==result,"JSON round trip")
            if key=="engine":
                w.set_mode(True)
                shot("engine")
                w.set_mode(False)
            mark("Complete "+key)
        p=results["airfoil"]["tables"]["polar"][1]
        cp=[s["Cp"] for s in results["airfoil"]["tables"]["pressure"] if s["point"]==2]
        wing=results["wing"]["tables"]["wing"][-1]
        def metric(k,i=0):
            return results[k]["metrics"][i][1]
        for v,ref,tol in (
                (p["CL"],.2384,.0001),(p["CD"],.00569,.00001),(p["CM"],-.0522,.0001),
                (cp[60],-.50383,.0001),(wing["CLtot"],.60288,.0001),(wing["CDind"],.0146609,1e-5),
                (metric("cycle"),35.12341334887,1e-6),(metric("engine"),139.72587513,1e-4),
                (metric("engine",1),34.35502894,1e-4)):
            require(abs(v-ref)<=tol,f"Numerical mismatch {v} vs {ref}")
        require(metric("verify")=="75 / 75","Analytic references failed")
        mark("XFOIL, AVL, heat efficiency, thrust, TSFC and analytic baselines")
        original=project.latest("airfoil")
        w.navigate("airfoil")
        w.set_step(0)
        form=w.page.form
        code=form.controls["naca"]
        code.setText("63-")
        require(not w.page.run_button.isEnabled() and w.page.drawing.isHidden(),"Partial NACA accepted")
        for example in ("23012","23112","64A410","63-412"):
            action=next(a for a in form.naca_menu.actions() if a.text().startswith(example+" "))
            action.trigger()
            require(code.text()==example and not w.page.drawing.error and not w.page.drawing.isHidden(),
                    "Missing NACA preview "+example)
        code.setText("653218")
        require(project.values["airfoil"]["naca"]=="65(3)-218","Lost compact NACA designation")
        code.setText("63-412")
        form.controls["start"].setText("0")
        form.controls["end"].setText("4")
        if not form.expanded:
            form.toggle()
        form.controls["panel_check"].setCurrentIndex(1)
        w.switch_language()
        w.switch_language()
        require(project.values["airfoil"]["panel_check"],"Panel check setting lost")
        w.start_tutorial()
        w.page.tutorial.forward.click()
        shot("naca")
        w.page.run_button.click()
        finish()
        extended=project.latest("airfoil")
        require(extended is not None and extended!=original,"Extended XFOIL case failed")
        new=project.result(extended)
        grids=new["tables"]["sensitivity"]
        require(len(grids)==3 and grids[0]["check_status"]=="ok"
                and abs(grids[0]["CL"]-.3615)<.0002,"6-series polar or mesh check mismatch")
        panel=w.page.result_view
        require("0.3615" in w.page.tutorial.body.text() and "63-412" in w.page.tutorial.body.text(),
                "Tutorial did not follow the active polar")
        panel.tables.choice.setCurrentIndex(panel.tables.names.index("sensitivity"))
        panel.tabs.setCurrentIndex(1)
        shot("sensitivity")
        check_pickers(panel.tables.choice)
        # Exercise the same menu a user sees while a non-coordinate table
        # is selected. The export must contain the solver's input profile.
        dat=out/"翼型 63-412.dat"
        original_picker=w.pick_save
        try:
            w.pick_save=lambda *_:dat
            next(action for action in w.page.export_button.menu().actions()
                 if action.text().startswith("DAT ")).trigger()
        finally:
            w.pick_save=original_picker
        model,inputs=import_parameters(dat)
        require(model=="airfoil" and len(inputs["coordinates"])==401 and
                all(abs(x-row["x"])<1e-10 and abs(y-row["y"])<1e-10
                    for (x,y),row in zip(inputs["coordinates"],new["tables"]["contour"],strict=True)),
                "Exported contour lost the unit chord reference")
        mark("DAT menu and unit chord reimport")
        w.set_mode(True)
        w.page.form.controls["naca"].setText("23012")
        check_inputs()
        require("0.3615" not in w.page.tutorial.body.text(),"Stale tutorial after editing")
        w.page.form.controls["naca"].setText("63-412")
        require("0.3615" in w.page.tutorial.body.text(),"Tutorial did not match restored data")
        w.set_mode(False)
        w.restore(original)
        mark("NACA presets, six-series polar and two panel grids")
        w.navigate("flow")
        w.page.result_step.click()
        w.set_step(0)
        w.page.form.controls["mach"].setText("0.455432106")
        w.run_task()
        finish()
        pair=[r for r in project.runs if r["module"]=="flow"]
        compare=CompareView(w,pair)
        require(len(compare.rows)>=4,"No input differences")
        compare.show()
        events()
        compare.close()
        # A repeated run has the same inputs. History, display and export
        # must still select the exact run that the user chose.
        w.run_task()
        finish()
        require(project.latest("flow")["id"]!=pair[1]["id"],"No duplicate run")
        w.set_mode(True)
        w.case_buttons[pair[1]["id"]].click()
        require(w.case_buttons[pair[1]["id"]].isChecked(),"Project tree selection lost")
        w.switch_language()
        w.set_mode(False)
        w.set_mode(True)
        require(w.page.result_view.task["id"]==pair[1]["id"],"History selection changed")
        original_picker=w.pick_save
        w.pick_save=lambda *_:out/"历史 run.json"
        w.do_export("json")
        w.pick_save=original_picker
        require(read(out/"历史 run.json")==project.result(pair[1]),"Wrong historical export")
        w.switch_language()
        w.set_mode(False)
        for dialog in (History(w),Resources(w)):
            dialog.show()
            events()
            dialog.close()
            dialog.deleteLater()
        mark("History, compare and resources")
        if "--deep" in sys.argv:
            w.navigate("engine")
            w.project.values["engine"].update(study="bpr_fpr",grid=21,workers=2)
            w.run_task()
            end=time.monotonic()+220
            while w.queue.busy and (w.queue.percent<3 or not w.queue.active):
                events()
                require(time.monotonic()<end,"Map failed to progress")
                time.sleep(.05)
            w.queue.cancel(True)
            finish()
            job=project.runs[-1]
            require(job["state"]=="cancelled","Unable to cancel")
            w.queue.resume(job)
            finish(900)
            result=project.result(job)
            require(result["resumed"]>0 and len(result["tables"]["engine_map"])==441,"Resume mismatch")
            record["map"]={"reused":result["resumed"],"warnings":result["warnings"]}
            mark("Two-process scan cancelled and resumed, 441 points")
        cloned=project.save_as(out/"保存 copy"/"project.aero")
        reopened=Project.load(project.lib,cloned.path)
        require(project.values==reopened.values,"Parameter round trip")
        require(reopened.active_result("flow")["id"]==pair[1]["id"],"History selection lost")
        require(digest(reopened.result(reopened.latest("airfoil")))==digest(results["airfoil"]),"Result round trip")
        saved=next(t for t in reopened.runs if t["id"]==extended["id"])
        require(digest(reopened.result(saved))==digest(new),"NACA project round trip")
        w.close()
        events()
        mark("Save, restore and close")
        record["ok"]=True
        write(status,record)
        return 0
    except BaseException:
        hook(*sys.exc_info())
        if sys.stderr is not None:
            traceback.print_exc()
        return 1
