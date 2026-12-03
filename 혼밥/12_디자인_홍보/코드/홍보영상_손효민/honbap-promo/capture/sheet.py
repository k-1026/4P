import sys
from PIL import Image
names=sys.argv[2].split(',')
ims=[Image.open(n+'.png').resize((390,605)) for n in names]
W=Image.new('RGB',(400*len(ims)-10,605),'black')
for i,im in enumerate(ims): W.paste(im,(i*400,0))
W.save(sys.argv[1])
