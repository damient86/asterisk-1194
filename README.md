# Asterisk-1194
Telecom Australia Speaking Clock for Asterisk PBX

This is an python script for asterisk AGI that attempts to simulate the former Telecom Australia/Telstra 1194 time service. Some of the cadence is not perfectly authentic but the timekeeping is accurate.

Original sounds from [ryanmonro/george](https://github.com/ryanmonro/george) - Thank you!


## Installation

Assumes standard Asterisk 22 installation on Debian based system. <ins>Python 3 is required.</ins>  
Also tested and working on a FreePBX 17 instance - ensure the alternate configuration file is used as below.

Run the following commands from a directory where you have permission to download files:
- Clone repo locally: ```git clone https://github.com/damient86/asterisk-1194.git```
- Move into local repo: ```cd /asterisk-1194/```
- Move script into place: ```sudo mv 1194.py /var/lib/asterisk/agi-bin/```
- Make executable: ```sudo chmod +x /var/lib/asterisk/agi-bin/1194.py```
- Create sound folder: ```sudo mkdir /var/lib/asterisk/sounds/1194```
- Move all sounds: ```sudo mv 1194/* /var/lib/asterisk/sounds/1194/```

## Configuration

Make the following changes to ```/etc/asterisk/extensions.conf```  
<ins>If you are using FreePBX</ins> edit ```/etc/asterisk/extensions_custom.conf``` instead, as *FreePBX will overwrite the standard file.*

Place the following in the `[from-internal]` block, addding `[from-internal]` itself in the case that it does not yet exist.


```
;;1194 Modern Telecom Speaking Clock
exten => 1194,1,NoOp(Dialing 1194 Speaking Clock)
 same => n,Goto(talking-clock-1194,s,1)
```
(Replace the ```1194``` immeditely following ```exten =>``` to use any number you like - do not change anything else.)

This allows the number to be dialed from other extensions internal to the PBX. The handling of calls originating outside of the local environment is outside the scope of this document - please consult Asterisk documentation.


The next section can go at the bottom of the `[from-internal]` block, or at the bottom of the file.

```
[talking-clock-1194]
exten => s,1,NoOp(1194 Speaking Clock)
 same => n,Progress()
 same => n,Playtones(400*25/400,0/200,400*25/400,0/2000)

; Calculate next 10-second block
 same => n,Set(FutureTime=$[${EPOCH} + 10])
 same => n,Set(SpeakTime=$[${FutureTime} - $[${FutureTime} % 10]])
 same => n,Set(MaxConnectTime=$[${SpeakTime} + 180])

; Ring cycle until end of existing block
 same => n(wait_loop),GotoIf($[${SpeakTime} - ${EPOCH} <= 1]?do_answer:do_wait)
 same => n(do_wait),Wait(0.2)
 same => n,Goto(wait_loop)

; Answer on the block boundary and hand off to AGI
 same => n(do_answer),StopPlaytones()
 same => n,Answer()
 same => n(loop),GotoIf($[${EPOCH} >= ${MaxConnectTime}]?hangup)
 same => n,AGI(1194.py)
 same => n,GotoIf($["${AGISTATUS}" = "HANGUP"]?hangup)
 same => n,Goto(loop)

 same => n(hangup),Hangup()
 exten => h,1,Hangup()
```

Reload dialplan configuration to enable.
```sudo asterisk -rx "dialplan reload"```
