#import <AVFoundation/AVFoundation.h>
#import <ScreenSaver/ScreenSaver.h>
@interface VioletEyeView : ScreenSaverView {
  AVQueuePlayer *player;
  AVPlayerLooper *loop;
  AVPlayerLayer *video;
}
@end
@implementation VioletEyeView
- (void)startAnimation {
  [super startAnimation];
  if (player) {
    [player play];
    return;
  }
  NSURL *u = [[NSBundle bundleForClass:self.class] URLForResource:@"eye"
                                                    withExtension:@"mp4"];
  self.wantsLayer = YES;
  player = [AVQueuePlayer new];
  player.muted = YES;
  loop = [AVPlayerLooper
      playerLooperWithPlayer:player
                templateItem:[AVPlayerItem playerItemWithURL:u]];
  video = [AVPlayerLayer playerLayerWithPlayer:player];
  video.videoGravity = AVLayerVideoGravityResizeAspect;
  video.frame = self.bounds;
  video.autoresizingMask = kCALayerWidthSizable | kCALayerHeightSizable;
  [self.layer addSublayer:video];
  [player play];
}
- (void)stopAnimation {
  [player pause];
  [super stopAnimation];
}
@end
