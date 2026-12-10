// Ghidra-Headless postScript: .rdt-Serialisierung der AnyTone D890UV CPS finden.
//
// Strategie: Xrefs auf bekannte Format-Strings ("V1320" = File-Magic,
// "Scan_Pri_Current" = Scan-State) auflisten und die enthaltenden
// Funktionen dekompilieren. Ausgabe landet in der Konsole/Log.
//
// Lauf:
//   analyzeHeadless.bat <projdir> RdtRE -import D890UV.exe ^
//     -postScript RdtSerializerXref.java -scriptPath <dieses dir>

import java.util.HashSet;
import java.util.Set;

import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.Reference;
import ghidra.program.model.symbol.ReferenceIterator;
import ghidra.program.model.symbol.ReferenceManager;

public class RdtSerializerXref extends GhidraScript {

    // File-Offsets aus der String-Analyse (PE: ImageBase 0x400000,
    // .text rawoff==VA, d. h. VA = ImageBase + Offset)
    private static final long[] TARGETS = {
        0x43c48cL, // "V1320"
        0x452d40L, // "Scan_Pri_Current"
        0x458f60L, // "ScanList"
    };

    @Override
    public void run() throws Exception {
        DecompInterface ifc = new DecompInterface();
        ifc.openProgram(currentProgram);
        ReferenceManager rm = currentProgram.getReferenceManager();

        for (long t : TARGETS) {
            Address strAddr = toAddr(t);
            println("==== String @" + strAddr + " ====");
            ReferenceIterator it = rm.getReferencesTo(strAddr);
            Set<Function> funcs = new HashSet<>();
            while (it.hasNext()) {
                Reference r = it.next();
                Function f = getFunctionContaining(r.getFromAddress());
                println("  xref von " + r.getFromAddress() +
                        (f != null ? " in " + f.getName() + " @" + f.getEntryPoint() : ""));
                if (f != null) funcs.add(f);
            }
            for (Function f : funcs) {
                println("---- decompile " + f.getName() + " @" + f.getEntryPoint() + " ----");
                DecompileResults res = ifc.decompileFunction(f, 120, null);
                if (res.decompileCompleted()) {
                    println(res.getDecompiledFunction().getC());
                } else {
                    println("!! decompile fehlgeschlagen: " + res.getErrorMessage());
                }
            }
        }
        ifc.dispose();
    }
}
