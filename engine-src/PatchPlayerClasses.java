import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.jar.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

public class PatchPlayerClasses implements Opcodes {
    private static final String CLASS_SELECT_TARGET = "com/pixelcite/turnbattle/ClassSelectScreen.class";
    private static final String CLASS_SELECT_OWNER = "com/pixelcite/turnbattle/ClassSelectScreen";
    private static final String CREATION_TARGET = "com/pixelcite/turnbattle/CharacterCreationScreen.class";
    private static final String CREATION_OWNER = "com/pixelcite/turnbattle/CharacterCreationScreen";
    private static final String SERVER_TARGET = "com/pixelcite/turnbattle/TurnBattleMod.class";
    private static final String PC = "com/pixelcite/turnbattle/PlayerClass";
    private static final LinkedHashSet<String> ALLOWED = new LinkedHashSet<>(Arrays.asList("PSI_USER", "LIGHTNER", "SOUL_MAGE"));

    public static void main(String[] args) throws Exception {
        if (args.length < 3) throw new IllegalArgumentException("Usage: input.jar output.jar CLASS...");
        Path input = Path.of(args[0]), output = Path.of(args[1]);
        List<String> selected = new ArrayList<>(Arrays.asList(args).subList(2, args.length));
        if (selected.isEmpty()) throw new IllegalArgumentException("Select at least one player class");
        for (String c : selected) if (!ALLOWED.contains(c)) throw new IllegalArgumentException("Unsupported player class: " + c);

        boolean classSelectFound = false, creationFound = false, serverFound = false;
        try (JarFile jar = new JarFile(input.toFile()); JarOutputStream out = new JarOutputStream(Files.newOutputStream(output))) {
            Enumeration<JarEntry> en = jar.entries();
            while (en.hasMoreElements()) {
                JarEntry old = en.nextElement();
                byte[] data;
                try (InputStream in = jar.getInputStream(old)) { data = in.readAllBytes(); }
                if (CLASS_SELECT_TARGET.equals(old.getName())) {
                    data = patchClassSelect(data, selected);
                    classSelectFound = true;
                } else if (CREATION_TARGET.equals(old.getName())) {
                    data = patchCharacterCreation(data, selected);
                    creationFound = true;
                } else if (SERVER_TARGET.equals(old.getName())) {
                    data = patchServerMapping(data, selected);
                    serverFound = true;
                }
                JarEntry e = new JarEntry(old.getName());
                e.setTime(old.getTime());
                out.putNextEntry(e);
                if (!old.isDirectory()) out.write(data);
                out.closeEntry();
            }
        }
        if (!classSelectFound) throw new IllegalStateException("Target class not found: " + CLASS_SELECT_TARGET);
        if (!creationFound) throw new IllegalStateException("Target class not found: " + CREATION_TARGET);
        if (!serverFound) throw new IllegalStateException("Target class not found: " + SERVER_TARGET);
        try (JarFile verify = new JarFile(output.toFile())) {
            for (String target : List.of(CLASS_SELECT_TARGET, CREATION_TARGET, SERVER_TARGET)) {
                if (verify.getEntry(target) == null) throw new IllegalStateException("Output verification failed: " + target);
            }
        }
        System.out.println("Player attunements enabled: " + String.join(", ", selected));
    }

    private static byte[] patchClassSelect(byte[] bytes, List<String> selected) {
        ClassNode cn = read(bytes);
        MethodNode clinit = null, choose = null;
        for (MethodNode m : cn.methods) {
            if (m.name.equals("<clinit>")) clinit = m;
            if (m.name.equals("choose") && m.desc.equals("(I)V")) choose = m;
        }
        if (clinit == null || choose == null) throw new IllegalStateException("ClassSelectScreen structure changed; no patch applied");
        replaceClassSelectClinit(clinit, selected);
        patchChoose(choose);
        return write(cn);
    }

    private static byte[] patchCharacterCreation(byte[] bytes, List<String> selected) {
        ClassNode cn = read(bytes);
        MethodNode clinit = null;
        for (MethodNode m : cn.methods) if (m.name.equals("<clinit>")) clinit = m;
        if (clinit == null) throw new IllegalStateException("CharacterCreationScreen has no static initializer");

        AbstractInsnNode first = clinit.instructions.getFirst();
        AbstractInsnNode end = null;
        for (AbstractInsnNode n = first; n != null; n = n.getNext()) {
            if (n instanceof FieldInsnNode f && n.getOpcode() == PUTSTATIC &&
                    f.owner.equals(CREATION_OWNER) && f.name.equals("ATTUNEMENT_COLORS")) {
                end = n;
                break;
            }
        }
        if (first == null || end == null) throw new IllegalStateException("Attunement arrays were not found in CharacterCreationScreen");

        InsnList replacement = new InsnList();
        addStringArray(replacement, selected.stream().map(PatchPlayerClasses::attunementName).toArray(String[]::new));
        replacement.add(new FieldInsnNode(PUTSTATIC, CREATION_OWNER, "ATTUNEMENT_NAMES", "[Ljava/lang/String;"));
        addStringArray(replacement, selected.stream().map(PatchPlayerClasses::attunementDescription).toArray(String[]::new));
        replacement.add(new FieldInsnNode(PUTSTATIC, CREATION_OWNER, "ATTUNEMENT_DESC", "[Ljava/lang/String;"));
        pushInt(replacement, selected.size());
        replacement.add(new IntInsnNode(NEWARRAY, T_INT));
        for (int i = 0; i < selected.size(); i++) {
            replacement.add(new InsnNode(DUP));
            pushInt(replacement, i);
            replacement.add(new LdcInsnNode(color(selected.get(i))));
            replacement.add(new InsnNode(IASTORE));
        }
        replacement.add(new FieldInsnNode(PUTSTATIC, CREATION_OWNER, "ATTUNEMENT_COLORS", "[I"));
        clinit.instructions.insertBefore(first, replacement);
        removeRange(clinit.instructions, first, end);
        return write(cn);
    }

    private static byte[] patchServerMapping(byte[] bytes, List<String> selected) {
        ClassNode cn = read(bytes);
        boolean patched = false;
        for (MethodNode m : cn.methods) {
            if (!containsField(m, "com/pixelcite/turnbattle/BattleData$PlayerProgress", "playerRace") ||
                !containsField(m, "com/pixelcite/turnbattle/BattleData$PlayerProgress", "playerClass")) continue;

            for (AbstractInsnNode n = m.instructions.getFirst(); n != null; n = n.getNext()) {
                if (!(n instanceof TypeInsnNode t) || n.getOpcode() != ANEWARRAY || !t.desc.equals(PC)) continue;
                if (!containsClassFieldsBeforeStore(n)) continue;

                AbstractInsnNode start = previousReal(n);
                AbstractInsnNode end = n;
                int local = -1;
                for (AbstractInsnNode p = n.getNext(); p != null; p = p.getNext()) {
                    if (p instanceof VarInsnNode v && p.getOpcode() == ASTORE) {
                        end = p;
                        local = v.var;
                        break;
                    }
                }
                if (start == null || local < 0) continue;

                InsnList replacement = new InsnList();
                pushInt(replacement, selected.size());
                replacement.add(new TypeInsnNode(ANEWARRAY, PC));
                for (int i = 0; i < selected.size(); i++) {
                    replacement.add(new InsnNode(DUP));
                    pushInt(replacement, i);
                    replacement.add(new FieldInsnNode(GETSTATIC, PC, selected.get(i), "L" + PC + ";"));
                    replacement.add(new InsnNode(AASTORE));
                }
                replacement.add(new VarInsnNode(ASTORE, local));
                m.instructions.insertBefore(start, replacement);
                removeRange(m.instructions, start, end);
                patched = true;
                break;
            }
            if (patched) break;
        }
        if (!patched) throw new IllegalStateException("The server-side character creation class mapping changed; no patch applied");
        return write(cn);
    }

    private static boolean containsClassFieldsBeforeStore(AbstractInsnNode start) {
        Set<String> found = new HashSet<>();
        int steps = 0;
        for (AbstractInsnNode n = start; n != null && steps++ < 45; n = n.getNext()) {
            if (n instanceof FieldInsnNode f && n.getOpcode() == GETSTATIC && f.owner.equals(PC)) found.add(f.name);
            if (n.getOpcode() == ASTORE) break;
        }
        return found.contains("PSI_USER") && found.contains("LIGHTNER") && found.contains("SOUL_MAGE");
    }

    private static boolean containsField(MethodNode m, String owner, String name) {
        for (AbstractInsnNode n = m.instructions.getFirst(); n != null; n = n.getNext()) {
            if (n instanceof FieldInsnNode f && f.owner.equals(owner) && f.name.equals(name)) return true;
        }
        return false;
    }

    private static void replaceClassSelectClinit(MethodNode m, List<String> selected) {
        InsnList x = new InsnList();
        pushInt(x, selected.size()); x.add(new TypeInsnNode(ANEWARRAY, PC));
        for (int i = 0; i < selected.size(); i++) {
            x.add(new InsnNode(DUP)); pushInt(x, i);
            x.add(new FieldInsnNode(GETSTATIC, PC, selected.get(i), "L" + PC + ";"));
            x.add(new InsnNode(AASTORE));
        }
        x.add(new FieldInsnNode(PUTSTATIC, CLASS_SELECT_OWNER, "CLASSES", "[L" + PC + ";"));
        pushInt(x, selected.size()); x.add(new TypeInsnNode(ANEWARRAY, "[Ljava/lang/String;"));
        for (int i = 0; i < selected.size(); i++) {
            x.add(new InsnNode(DUP)); pushInt(x, i); addPreview(x, selected.get(i)); x.add(new InsnNode(AASTORE));
        }
        x.add(new FieldInsnNode(PUTSTATIC, CLASS_SELECT_OWNER, "PREVIEWS", "[[Ljava/lang/String;"));
        pushInt(x, selected.size()); x.add(new IntInsnNode(NEWARRAY, T_INT));
        for (int i = 0; i < selected.size(); i++) {
            x.add(new InsnNode(DUP)); pushInt(x, i); x.add(new LdcInsnNode(color(selected.get(i)))); x.add(new InsnNode(IASTORE));
        }
        x.add(new FieldInsnNode(PUTSTATIC, CLASS_SELECT_OWNER, "CLASS_COLORS", "[I"));
        x.add(new InsnNode(RETURN));
        m.instructions.clear(); m.tryCatchBlocks.clear(); m.localVariables = null; m.instructions.add(x);
    }

    private static void patchChoose(MethodNode m) {
        boolean done = false;
        for (AbstractInsnNode n = m.instructions.getFirst(); n != null; n = n.getNext()) {
            if (n.getOpcode() == ILOAD && ((VarInsnNode) n).var == 1) {
                AbstractInsnNode next = n.getNext();
                if (next instanceof MethodInsnNode mi && mi.name.equals("method_53002")) {
                    InsnList r = new InsnList();
                    r.add(new FieldInsnNode(GETSTATIC, CLASS_SELECT_OWNER, "CLASSES", "[L" + PC + ";"));
                    r.add(new VarInsnNode(ILOAD, 1));
                    r.add(new InsnNode(AALOAD));
                    r.add(new MethodInsnNode(INVOKEVIRTUAL, "java/lang/Enum", "ordinal", "()I", false));
                    m.instructions.insertBefore(n, r); m.instructions.remove(n); done = true; break;
                }
            }
        }
        if (!done) throw new IllegalStateException("Class selection packet structure changed; no patch applied");
    }

    private static String attunementName(String c) {
        return switch (c) {
            case "PSI_USER" -> "PSI";
            case "LIGHTNER" -> "Magic";
            case "SOUL_MAGE" -> "Soul Power";
            case "ORI" -> "Lunar Spirit";
            default -> c;
        };
    }

    private static String attunementDescription(String c) {
        return switch (c) {
            case "PSI_USER" -> "Psychic based abilities. Great damage and extremely versatile,\ntakes time to develop their full potential.";
            case "LIGHTNER" -> "Magical spells conjured from darkness, among unconventional ways\nto deal damage. Unique gimmicks and good at maintaining allies HP.";
            case "SOUL_MAGE" -> "Light shining from your Soul Trait to create unique abilities.\nEvery Soul Trait has a different set of upgradeable skills and gimmicks.";
            case "ORI" -> "Lunar support skills unique to Ori.\nShape moonlight into healing, protection, and powerful lunar attacks.";
            default -> "";
        };
    }

    private static void addPreview(InsnList x, String c) {
        String[] values = switch (c) {
            case "PSI_USER" -> new String[]{"PSI Fire ?", "PSI Freeze ?", "PSI Thunder ?", "PSI Shield ?", "Brainshock", "PSI Starstorm ?"};
            case "LIGHTNER" -> new String[]{"Heal Prayer", "Rude Buster", "Ice Shock", "Snowgrave", "Pacify", "Gigaflare"};
            case "SOUL_MAGE" -> new String[]{"Struggle (no soul)", "Strike / Mend / Pulse", "Surge / Bind / Channel", "Apex (lvl 21+)", "", ""};
            case "ORI" -> new String[]{"Moonbeam", "Moonmend", "Lunar Veil", "Full Moon", "Eclipse Ward", "Moonfall"};
            default -> throw new IllegalArgumentException(c);
        };
        addStringArray(x, values);
    }

    private static void addStringArray(InsnList x, String[] values) {
        pushInt(x, values.length); x.add(new TypeInsnNode(ANEWARRAY, "java/lang/String"));
        for (int i = 0; i < values.length; i++) {
            x.add(new InsnNode(DUP)); pushInt(x, i); x.add(new LdcInsnNode(values[i])); x.add(new InsnNode(AASTORE));
        }
    }

    private static int color(String c) {
        return switch (c) {
            case "PSI_USER" -> -12285697;
            case "LIGHTNER" -> -2276097;
            case "SOUL_MAGE" -> -7798972;
            case "ORI" -> -16711681;
            default -> -7829368;
        };
    }

    private static ClassNode read(byte[] bytes) {
        ClassNode cn = new ClassNode();
        new ClassReader(bytes).accept(cn, 0);
        return cn;
    }

    private static byte[] write(ClassNode cn) {
        ClassWriter cw = new ClassWriter(ClassWriter.COMPUTE_MAXS);
        cn.accept(cw);
        return cw.toByteArray();
    }

    private static AbstractInsnNode previousReal(AbstractInsnNode n) {
        AbstractInsnNode p = n.getPrevious();
        while (p != null && (p.getType() == AbstractInsnNode.LABEL || p.getType() == AbstractInsnNode.LINE || p.getType() == AbstractInsnNode.FRAME)) p = p.getPrevious();
        return p;
    }

    private static void removeRange(InsnList list, AbstractInsnNode start, AbstractInsnNode end) {
        AbstractInsnNode n = start;
        while (n != null) {
            AbstractInsnNode next = n.getNext();
            list.remove(n);
            if (n == end) break;
            n = next;
        }
    }

    private static void pushInt(InsnList x, int v) {
        if (v >= -1 && v <= 5) x.add(new InsnNode(ICONST_0 + v));
        else if (v <= 127) x.add(new IntInsnNode(BIPUSH, v));
        else x.add(new LdcInsnNode(v));
    }
}
