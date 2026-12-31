"""The scripts port/src/qb_tests.blood runs, in the words of tools/qb_asm.py.
They are made up for the tests and hold nothing from the disc."""

# Values as tools/build_qb.py keeps them.
import pak

INT, STRUCT, ARRAY = 1, 6, 7

GLOBALS = {
    'numbers': (ARRAY, [(0, (INT, 10)), (0, (INT, 20)), (0, (INT, 30))]),
    'picked': (INT, 7),
    'tally': (INT, 0),
    'thing': (STRUCT, [(pak.qbkey('tally'), (INT, 7))]),
    'marked': (INT, 0),
    'observed': (INT, 0),
}

SCRIPTS = {
    'arrays': """
list = [ 1 2 [ 3 4 ] ]
second = ( <list> [ 1 ] )
inner = ( <list> [ 2 ] [ 1 ] )
i = 2
global = ( $numbers [ <i> ] )
named = ( ( numbers ) [ 0 ] )
""",
    'give_back': """
return doubled = ( <n> * 2 ) extra = 5 true
""",
    'no_return': """
x = 1
""",
    'on_exit_tail': """
change tally = 1
OnExitRun on_exit_ran
change tally = 2
""",
    'on_exit_nested_caller': """
change tally = 1
on_exit_nested
change tally = 3
""",
    'on_exit_nested': """
OnExitRun on_exit_ran
change tally = 2
""",
    'on_exit_ran': """
change observed = $tally
change marked = 1
""",
    'on_exit_wait': """
change tally = 1
OnExitRun on_exit_ran
change tally = 2
WaitOneGameFrame
change tally = 3
""",
    'returns': """
if give_back n = 21
got = 1
endif
if no_return
wrong = 1
endif
give_back n = 1
""",
    'choose': """
switch <what>
case 1
out = 10
case 2
case 3
out = 23
case four
out = 4
default
out = 99
endswitch
""",
    'count': """
total = 0
begin
total = ( <total> + 1 )
repeat <times>
forever = 0
begin
forever = ( <forever> + 1 )
if ( <forever> = 4 )
break
endif
repeat
grid = 0
begin
begin
grid = ( <grid> + 1 )
repeat 3
repeat 2
""",
    'take_struct': """
seen = ( <a> + <b> )
return sum = <seen>
""",
    'structs': """
b = 4
s = { a = 3 b = <b> inner = { c = 5 } }
a_of = ( <s> . a )
deep = ( <s> . inner . c )
take_struct <s>
first = <sum>
take_struct { a = 1 b = 1 }
second = <sum>
take_struct <...> a = 10
third = <sum>
all = <...>
whole = ( <all> . a_of )
if GotParam a_of
have = 1
endif
if GotParam nothing
have = 2
endif
""",
    'by_name': """
which = picked
value = $<which>
""",
    'no_global': """
x = $nowhere
""",
    'unported': """
MakeTea cups = 2
""",
    'dynamic': """
which = give_back
<which> n = 4
""",
    'draws': """
a = random ( 1 : 100 | 3 : 200 )
b = range p(5,8)
c = range p(0.5,1.5)
random ( 1 : d = 1 | 1 : d = 2 )
""",
    'repeats': """
last = 0
again = 0
begin
pick = norepeat ( 1 : 1 | 1 : 2 | 1 : 3 )
if ( <pick> = <last> )
again = ( <again> + 1 )
endif
last = <pick>
repeat 40
""",
    'shuffled': """
ones = 0
twos = 0
threes = 0
again = 0
last = 0
begin
pick = permute ( 1 : 1 | 1 : 2 | 1 : 3 )
if ( <pick> = 1 )
ones = ( <ones> + 1 )
elseif ( <pick> = 2 )
twos = ( <twos> + 1 )
else
threes = ( <threes> + 1 )
endif
if ( <pick> = <last> )
again = ( <again> + 1 )
endif
last = <pick>
repeat 30
""",
    'churn': """
keep = [ 1 2 3 4 5 6 7 8 ]
i = 0
begin
temp = [ <i> 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 ]
s = { t = <temp> k = <keep> }
i = ( <i> + 1 )
repeat 600
end = ( <s> . t [ 0 ] )
kept = ( <s> . k [ 7 ] )
""",
    'make_elements': """
CreateScreenElement type = containerelement id = box pos = p(100,200) alpha = 0.5 rgba = [ 255 128 64 255 ]
CreateScreenElement type = textelement parent = box text = 'hi' just = [ left top ] scale = 2.0
child = <id>
CreateScreenElement type = spriteelement parent = <child> id = leaf texture = tex
""",
    'morph_box': """
DoScreenElementMorph id = box pos = p(300,400) alpha = 1.0 scale = 3.0 rot_angle = 90 rgba = [ 0 0 0 0 ] time = 0.1 motion = <motion>
""",
    'set_box': """
SetScreenElementProps id = box pos = p(1,2) alpha = 0.25 scale = p(2,4) relative_scale
""",
    'member_morph': """
box : DoMorph pos = p(0,0) time = 0.05
after = 1
box : SetProps pos = p(7,8)
""",
    'destroy_children': """
DestroyScreenElement id = box preserve_parent
""",
    'destroy_box': """
DestroyScreenElement id = box
""",
    'engine': """
change tally = 5
got = $tally
list = [ 1 2 3 ]
GetArraySize <list>
size = <array_size>
s = { a = 1 marked }
AddParams <s>
added = <a>
if StructureContains structure = <s> marked
has_flag = 1
endif
if StructureContains structure = <s> a
has_member = 1
endif
if StructureContains structure = <s> zzz
wrong = 1
endif
FormatText checksumname = made 'thing_%d' d = 120 addtostringlookup
CreateScreenElement type = containerelement id = <made> pos = <nothing>
DoScreenElementMorph id = nobody alpha = 0
""",
    'change_field': """
change structurename = thing globalname = other newvalue = 1
""",
    'change_struct': """
change structurename = thing tally = 42
""",
    'change_missing': """
change structurename = missing tally = 1
""",
    'size': """
CreateScreenElement type = spriteelement id = plain texture = hud_rock_body
GetScreenElementDims id = plain
plain_w = <width>
plain_h = <height>
CreateScreenElement type = spriteelement id = untextured texture = no_such_texture
GetScreenElementDims id = untextured
untextured_w = <width>
CreateScreenElement type = textelement id = label text = 'ab'
""",
    'tree': """
CreateScreenElement type = containerelement id = base pos = p(100,100) scale = 0.5 just = [ left top ] rot_angle = 90
CreateScreenElement type = containerelement id = arm parent = base pos = p(20,0) scale = 2.0 z_priority = 10 just = [ left top ] alpha = 0.5
CreateScreenElement type = spriteelement id = pic parent = arm texture = hud_rock_body dims = p(40,20) just = [ left top ] alpha = 0.5
CreateScreenElement { type = spriteelement id = merged { parent = arm texture = hud_rock_body pos = p(3,4) } }
pic : settags morph = 1 final_pos = p(5,6)
GetScreenElementDims id = pic
w = <width>
h = <height>
""",
    'flat': """
CreateScreenElement type = spriteelement id = box texture = hud_rock_body pos = p(100,100) dims = p(40,20) just = [ left top ] rgba = [ 255 0 255 255 ] z_priority = 2
CreateScreenElement type = spriteelement id = under texture = hud_rock_body pos = p(100,100) dims = p(80,40) just = [ left top ] z_priority = 1
CreateScreenElement type = spriteelement id = gone texture = hud_rock_body pos = p(400,100) just = [ left top ] dims = p(40,40)
SetScreenElementProps id = gone hide
""",
    'words': """
CreateScreenElement type = textelement id = score font = num_a9 text = '12' pos = p(500,100) just = [ right top ] font_spacing = 5 shadow shadow_offs = p(3,3) shadow_rgba [ 0 0 0 255 ]
score : setprops noshadow
""",
    'bad_method': """
box : Explode
""",
    'missing_param': """
out = <never>
""",
    'grab': """
gettags
tagbox : settags grabbed_id = <id> grabbed_pos = <bg_pos>
""",
    'make_grab': """
CreateScreenElement type = containerelement id = tagbox event_handlers = [ { focus grab } ] pos = p(1,2)
tagbox : settags bg_pos = p(7,8)
LaunchEvent type = focus target = tagbox
""",
    'array_only': """
list = [ { posL = p(1,2) posR = p(3,4) } ]
which = 0
y = ( <list> [ <which> ] )
""",
    'list_dot': """
list = [ { posL = p(1,2) posR = p(3,4) } ]
which = 0
x = ( <list> [ <which> ] ) . posL
a = ( <x> . p(1,0) )
b = ( <x> . p(0,1) )
neg = ( <which> -1 )
fneg = ( 4.0 -2.5 )
""",
}
